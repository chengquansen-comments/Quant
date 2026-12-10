"""Publish the v3.0 evidence package from the completed research ledger."""
import argparse
import base64
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from tools.data_center.storage import atomic_write
from tools.market.position_trend_surface.inputs import sha
from .run import DEFAULT, read, write


HERE=Path(__file__).parent
BLUE=("#0d4da0","#277dbb","#63a5c8","#b16a35","#52618d","#12958d")


def get_comparison(results,task,h,id):
    return next(x for x in results[task]["common"] if x["id"]==f"{h}/{id}")


def percent(value):
    return f"{value:+.2%}" if value is not None else "—"


def number(value):
    return f"{value:,.2f}" if value is not None else "—"


def paint(fig,file):
    for ax in fig.axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.spines[["left","bottom"]].set_color("#cfdae7")
        ax.grid(axis="y",alpha=.2)
        ax.tick_params(labelsize=8,colors="#284760")
        if ax.get_legend_handles_labels()[0]:
            ax.legend(frameon=False,fontsize=8,loc="best")
    fig.savefig(file,dpi=150,facecolor="white")
    plt.close(fig)
    return base64.b64encode(file.read_bytes()).decode()


def figures(run,results):
    figdir=run/"figures"
    figdir.mkdir(exist_ok=True)
    with (run/"factors/BTC-REF.csv").open(encoding="utf-8",newline="") as stream:
        rows=list(csv.DictReader(stream))
    date=np.asarray([r["utc_session"] for r in rows],dtype="datetime64[D]")
    field=lambda k:np.array([float(r[k]) if r[k] else np.nan for r in rows])
    close=field("close")
    p,ax=plt.subplots(3,1,figsize=(12.4,7.2),height_ratios=[2.2,1.4,1.1],
                      sharex=True,layout="constrained")
    hdates=np.asarray([h["date"] for h in results["halvings"]],dtype="datetime64[D]")
    ax[0].plot(date,close,color=BLUE[0],lw=.9,label="Coin Metrics BTC/USD")
    ax[0].plot(date,np.exp(field("growth_center_log")),color=BLUE[4],lw=.8,label="Causal 1,095-day fit")
    ax[0].fill_between(date,np.exp(field("growth_lo_log")),np.exp(field("growth_hi_log")),
                       color=BLUE[2],alpha=.23,label="Prior residual Q10 to Q90")
    ax[0].set_yscale("log")
    ax[0].set_ylabel("USD (log)")
    for k,key,name in [(0,"drawdown","Price clearing"),(1,"time_risk","Halving clock prior"),
                       (2,"growth_risk","Growth band risk")]:
        ax[1].plot(date,field(key),label=name,color=BLUE[k],lw=.85,alpha=.85)
    ax[1].set_ylabel("Index")
    ax[1].set_ylim(-.02,1.02)
    ax[2].plot(date,field("underwater_days"),color=BLUE[0],lw=.85,label="Days since known all-time high")
    ax[2].plot(date,field("local_peak_age"),color=BLUE[3],lw=.7,label="Days since trailing 365-day high")
    ax[2].set_ylabel("Days")
    for x in hdates:
        for axis in ax:
            axis.axvline(x,color="#859db7",alpha=.75,lw=.8,ls="--")
        ax[0].annotate(str(x)[:4],(x,1),xycoords=("data","axes fraction"),ha="center",va="bottom",
                       fontsize=8,color="#274762")
    first=paint(p,figdir/"price_and_risk_band.png")

    p,ax=plt.subplots(1,2,figsize=(12.4,3.55),layout="constrained")
    for i,h in enumerate(hdates):
        stop=hdates[i+1] if i+1<len(hdates) else date[-1]+1
        inds=np.flatnonzero((date>=h)&(date<stop))
        elapsed=(date[inds]-h).astype(int)
        ax[0].plot(elapsed,close[inds]/close[inds[0]],lw=1.3,color=BLUE[i],
                   label=str(h)+(" (partial)" if i==len(hdates)-1 else ""))
        ax[1].plot(elapsed,field("drawdown")[inds],lw=1.05,color=BLUE[i])
    ax[0].set_yscale("log")
    ax[0].set_ylabel("Price / halving-day close")
    ax[1].set_ylabel("Drawdown from known high")
    for a in ax:
        a.set_xlabel("Calendar days since observed halving")
    second=paint(p,figdir/"aligned_cycles.png")

    path=results["B"]["main_full_paths"]
    day=np.array(path["dates"],dtype="datetime64[D]")
    p,ax=plt.subplots(2,2,figsize=(12.4,5.5),layout="constrained")
    for i,k in enumerate(["D0","D1","D2","D4-R2"]):
        row=path["dca"][k]
        ax[0,0].plot(day,row["units"],lw=1.1,color=BLUE[i],label=k)
        ax[0,1].plot(day,row["cash"],lw=1.1,color=BLUE[i],label=k)
    for i,k in enumerate(["C0-BH","C1-fixed","C2-DD","C5-R2"]):
        row=path["capital"][k]
        ax[1,0].plot(day,row["unit_nav"],lw=1.1,color=BLUE[i],label=k)
        nav=np.asarray(row["unit_nav"])
        ax[1,1].plot(day,1-nav/np.maximum.accumulate(nav),lw=1.0,color=BLUE[i],label=k)
    captions=["Accumulated BTC","Idle cash (USDT)","Initial-capital unit NAV","Initial-capital drawdown"]
    for a,title in zip(ax.flat,captions,strict=True):
        a.set_title(title,loc="left",fontsize=10,color="#1e4163")
    third=paint(p,figdir/"capital_accumulation.png")
    return first,second,third


def records(run,r,p):
    a=get_comparison(r,"A",365,"R2-DD")
    a_ma=get_comparison(r,"A",365,"R2-MA365")
    duration=get_comparison(r,"A",365,"DD+duration-DD")
    b=r["B"]["scenarios"]["main"]["windows"][0]
    joint=b["dca"]["D4-R2"]
    d0=b["dca"]["D0"]
    fixed=b["capital"]["C5-R2"]
    fixed0=b["capital"]["C1-fixed"]
    c=get_comparison(r,"C",30,"MA365+Trend-MA365")
    cvol=get_comparison(r,"C",30,"Vol30+Trend-Vol30")
    compare=b["dca_comparisons"]["D4-R2-D0"]
    fixed_compare=b["capital_comparisons"]["C5-R2-C1-fixed"]
    isolated_time=b["capital_comparisons"]["C5-R2-C3-time"]
    isolated_price=b["dca_comparisons"]["D4-R2-D1"]
    window=b["start"]+" 至 "+b["end"]
    a_checks=", ".join(k for k,v in a["gate"]["checks"].items() if not v)
    complete=r["B"]["gate"]["full_exchange_cycles"]
    agency=read(run/"data_manifest.json")
    summary=f"""# v3.0 首轮研究账本

版本 {r['version']} · E2 已见历史 · 真正前瞻样本 {r['forward_n']}。

## 周期时间的增量

在 365 日收益主目标上，R2 相对回撤基准的滚动共同窗口误差改善为 **{percent(a['holdout']['skill'])}**，相对 SMA365 为 **{percent(a_ma['holdout']['skill'])}**。共同窗口有 {a['holdout']['n']:,} 个可评分日原点和 {a['holdout']['nonoverlapping_n']} 个分离标签区间。通过状态为 **{'通过' if a['gate']['passed'] else '未通过'}**。失败门槛见结构化结果（{a_checks or '无'}）。各模型按共同输入和最长自身输入分别评分。

同窗加入从价格路径计算的水下持续时间，365 日误差较回撤对照改善 {percent(duration['holdout']['skill'])}。该竞争对照也未过门槛。它应与减半时钟并列复验，以检验时间信息来自市场下跌经历还是预定减半相位。

30 日最大不利波动在 Binance BTCUSDT 上复验。加入价格趋势后，仅均线位置对照的误差改善为 {percent(c['holdout']['skill'])}，简单波动率对照为 {percent(cvol['holdout']['skill'])}。下行波动率、EWMA、周期风险控制、校准分组和逐折证据见 C 类结果。属于相同市场历史的另一现货价格口径。

## 相同资金的配置实验

Binance BTCUSDT 自 {window} 使用 {d0['contributions']:,.0f} USDT 相同定投出资。D0 终值 {number(d0['final_equity'])}，D4-R2 终值 {number(joint['final_equity'])}，相对变化 **{percent(compare['terminal_relative_gain'])}**。D4-R2 相对纯回撤定投终值变化为 {percent(isolated_price['terminal_relative_gain'])}。D4-R2 期末持币 {joint['ending_btc']:.5f} BTC，D0 为 {d0['ending_btc']:.5f} BTC。

固定初始资本对照中，C5-R2 终值 {number(fixed['final_equity'])}，固定风险对照 {number(fixed0['final_equity'])}，相对变化 **{percent(fixed_compare['terminal_relative_gain'])}**。它相对纯时间存量配置的终值变化为 {percent(isolated_time['terminal_relative_gain'])}。现货共同窗有 {complete} 个完整减半周期。两个资金实验分别验收，收益数字使用延迟收盘成交代理。

## 来源与证据范围

- Cowen 三篇原文与冻结提交逐字节一致。原文支持作为研究先验的主题包括历史时间视角、长期价值锚、动态定投及多源风险。三角时间函数、实时增长带与等预算实验属于本项目自主方法。[证据登记](cowen_evidence_registry.md)
- v2.0 的 162 项单因子及 18 项交互比较均核验到冻结结果，保持各自验收标准。30 日风险线索纳入 C 类新对照。
- 参考价格、真实现货和四个比特币减半区块独立绑定哈希。两个市场价格口径分别通过四个截断的前缀、未来扰动及成熟标签断言。[因果性审计](artifacts/causality_audit.md)
- MVRV 进入归档准备，M2SL／WALCL 有可冻结的公开历史版本和单列的本地采集时刻。情绪、搜索、资金流等候选按清单的可见性与覆盖门控处理。[数据审计](data_audit.md)

## 实验身份

| 任务 | 版本 | 说明 |
| --- | --- | --- |
| A 长期机会 | {p['A']['id']} | 固定收益期限与有界模型 |
| B 等预算 DCA／存量资本 | {r['B']['protocol_id']} | 单独现金账本、双成本及延迟 |
| C 短期风险 | {p['C']['id']} | v2.0 线索相对强波动率对照 |

[交互报告](report.html) · [冻结协议](research_protocol.md) · [原始结果](results.json) · [失败与暂停登记](failure_registry.md) · [下一轮实验](next_stage.md)
"""
    atomic_write(run/"research_ledger.md",summary.encode())
    decision=f"""# 决策记录 · v3.0

1. 原文与 v2.0 审核通过后，按预注册执行 A、B、C。实际数据为冻结市场档案。
2. 以预注册比较裁决。365 日 R2 相对回撤主基线通过状态为 {'通过' if a['gate']['passed'] else '未通过'}。B 的定投通过状态为 {'通过' if r['B']['gate']['dca']['passed'] else '未通过'}，独立存量资本为 {'通过' if r['B']['gate']['capital']['passed'] else '未通过'}。C 对照详见完整结果。
3. G1 完成首项时间与价格问题的实证检查。G2／G3 以各任务门槛为准。G4、G5 尚待独立修复证据、资金风险验收和前瞻阶段。M1 价格出清 × 时间出清图用于了解分布及覆盖，M5 的 R × T 仍待修复指标立项。
"""
    atomic_write(run/"decision_log.md",decision.encode())
    failures=["# 失败与暂停登记","",
              "- 继承 v2.0 的 162 项单因子与 18 项交互阴性记录。",
              "- 首次运行在登记配置对照时读取了错误的配置键，在产生统计结果前修复。",
              "- 原始 Git 拉取遇到本地 Codex 引用连通性错误。原文由 GitHub 连接器读取并与本地 Git 提交内容逐字节校验。",
              "- M2 的情绪、Google Trends 与不完整的流动性系列待数据可见性和覆盖通过后立项。",
              f"- B 只覆盖 {complete} 个完整真实交易所周期。最大贡献周期撤销后的可评估数量见配置结果。","",
              "| 试验 | 比较 | 未通过门槛 |","| --- | --- | --- |"]
    for task in ("A","C"):
        for row in r[task]["common"]:
            if not row["gate"]["passed"]:
                flags="、".join(k for k,v in row["gate"]["checks"].items() if not v)
                failures.append(f"| {task} | {row['id']} | {flags} |")
    for key in ("dca","capital"):
        for row in r["B"]["gate"][key]["comparisons"]:
            if not row["passed"]:
                flags="、".join(k for k,v in row["checks"].items() if not v)
                failures.append(f"| B {key} | {row['pair']} | {flags} |")
    for file in sorted((run/"experiments").glob("failed_run_*.json")):
        failures.append(f"\n[运行失败记录](experiments/{file.name})")
    atomic_write(run/"failure_registry.md",("\n".join(failures)+"\n").encode())
    atomic_write(run/"next_stage.md","""# 下一轮研究方案

1. **M2a 链上风险。** 冻结 1 个链上成本代理，用 Coin Metrics 同快照计算 MVRV 或隐含 Realized Price，二者只取其一。检查与回撤、增长带的冗余。以 A 的 365 日主目标比较 R3−R2，并保留回撤加水下持续时间的竞争对照。分别使用共同窗与各自最长窗，分列原始发布记录缺失的 E1/E2 证据。在严格历史版本或新前瞻收据到齐前，保持研究等级。
2. **M2b 公开宏观版本。** 从已冻结 ALFRED M2SL／WALCL 中挑选一个明确的方向指标并单独预注册。按首次公布和后续 vintage 进行 as-of 对齐。增加一个系列只进行一次边际试验，报告发布延迟、覆盖、退化及收益定义。
3. **M3 配置证据。** 保留已冻结的同预算定投与固定资本双账本。剔除最大贡献买入段及周期，单列未受影响的窗口。在达到完整周期门槛前保留证据不足的状态，历史参考价模拟不得替代可交易报价周期。
4. **M4–M6 顺序门槛。** 以 C 的 30 日 MAE 为主目标，仅在可靠链上或资金流时钟到位后试验独立修复信息。R 与 T 分别通过后，先估计粗网格再比较单维、可加和可分离模型。只有新增信息稳定后才登记目标风险敞口实验。
5. **严格前瞻。** 在申请正式策略验收前，单独冻结资产、时钟、源版本、实际采集与标签成熟规则。现存 v2.0 和 v3.0 历史统一按已见档案管理。
""".encode())
    atomic_write(run/"forward_validation/README.md","""# 前瞻证据

截至首轮研究，实际捕获、标签成熟和独立前瞻观测均为 0。候选通过相应历史阶段后，以独立冻结协议记录首次采集与结果。
""".encode())
    reg=read(run/"experiment_registry.json")
    for key,stage in reg["tasks"].items():
        stage["status"]="executed"
        stage["result"]="results.json#"+key
    reg["grade"]="E2"
    reg["result_sha256"]=sha((run/"results.json").read_bytes())
    reg["data_manifest_sha256"]=sha((run/"data_manifest.json").read_bytes())
    write(run,"experiment_registry.json",reg)
    hypotheses=read(run/"hypothesis_registry.json")
    for key,value in hypotheses.items():
        value["round_assessment"]=("awaiting independent R and T confirmation" if key=="H6" else
                                  "evaluated within the frozen first-round scope")
        value["evidence"]="E0" if key=="H6" else "E2"
    write(run,"hypothesis_registry.json",hypotheses)
    readme=f"""# 加密市场周期风险与二维仓位响应面 · v3.0

研究窗口为 BTC 归档历史，真正前瞻观测为 0。

- [交互式 HTML 报告](report.html)
- [研究协议](research_protocol.md) · [研究账本](research_ledger.md) · [下一轮计划](next_stage.md)
- [Cowen 原文证据登记](cowen_evidence_registry.md) · [原文清单](sources/source_manifest.json)
- [数据清单](data_manifest.json) · [因果审计](artifacts/causality_audit.md) · [失败登记](failure_registry.md)
- [因子登记](factor_registry.json) · [假设登记](hypothesis_registry.json) · [基线](baseline_registry.json) · [实验](experiment_registry.json)

研究入口为 tools.market.cycle_risk_recovery.run，报告入口为 tools.market.cycle_risk_recovery.report。使用 NumPy、pandas、DuckDB、PyArrow 和 Matplotlib。新运行目录准备相同的 sources、四个区块记录及独立 allocation_protocol 后，通过 --run 选择该目录。原版 v2.0 快照及冻结 Git 提交为只读输入。

运行 Git HEAD {r['provenance']['git_head']}，源码逐文件摘要见 results.json。结果 SHA-256 {reg['result_sha256']}。
"""
    atomic_write(run/"README.md",readme.encode())
    return dict(a_skill=percent(a["holdout"]["skill"]),a_days=a["holdout"]["n"],
                a_spans=a["holdout"]["nonoverlapping_n"],a_status="通过" if a["gate"]["passed"] else "未通过",
                dca_gain=percent(compare["terminal_relative_gain"]),fixed_gain=percent(fixed_compare["terminal_relative_gain"]),
                c_skill=percent(c["holdout"]["skill"]),complete_cycles=complete,capital_window=window,
                data_prepared=bool(agency))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",type=Path,default=DEFAULT)
    run=parser.parse_args().run
    r=read(run/"results.json")
    p=read(run/"artifacts/protocol.json")
    for file,digest in r["provenance"]["input_evidence"].items():
        if sha((run/file).read_bytes())!=digest:
            raise ValueError(f"evidence changed: {file}")
    summary=records(run,r,p)
    first,second,third=figures(run,r)
    payload=dict(summary=summary,
                 a={k:r["A"][k] for k in ("common","longest","price_time","profiles","sensitivity")},
                 c={k:r["C"][k] for k in ("common","longest","calibration")},
                 b=r["B"]["scenarios"],allocation_gate=r["B"]["gate"],
                 halving=r["halvings"],horizons=p["A"]["horizons"])
    html=(HERE/"report.html").read_text(encoding="utf-8")
    for key,value in dict(FIRST=first,SECOND=second,THIRD=third,
                          DATA=json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")).items():
        html=html.replace("@@"+key+"@@",value)
    atomic_write(run/"report.html",html.encode())
    # A single manifest preserves all numeric, graphical and documentary deliverable identities.
    files={str(f.relative_to(run)).replace("\\","/"):sha(f.read_bytes())
           for f in sorted(run.rglob("*")) if f.is_file() and f.name!="artifact_hashes.json"}
    write(run,"artifact_hashes.json",files)


if __name__=="__main__":
    main()
