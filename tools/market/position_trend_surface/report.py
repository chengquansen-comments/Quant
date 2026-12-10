"""Render an offline HTML report and research ledger from verified evidence."""
import argparse
import base64
import csv
from html import escape
from io import BytesIO
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from tools.data_center.storage import atomic_write
from .inputs import sha


def figure(run, result, protocol):
    with (run/"daily_factors.csv").open(newline="",encoding="utf-8") as stream:
        rows=list(csv.DictReader(stream))
    dates=np.array([r["utc_session"] for r in rows],dtype="datetime64[D]")
    p_key,t_key=protocol["primary_pair"]
    price,p,t=[np.asarray([float(r[k]) if r[k] else np.nan for r in rows])
               for k in ("btc_usd",p_key,t_key)]
    fig=plt.figure(figsize=(13.5,5.5),layout="constrained",facecolor="white")
    grid=fig.add_gridspec(3,2,width_ratios=[2.15,1])
    ax0=fig.add_subplot(grid[0,0])
    axes=[ax0,fig.add_subplot(grid[1,0],sharex=ax0),fig.add_subplot(grid[2,0],sharex=ax0)]
    hold=np.datetime64(protocol["historical_holdout_start"])
    wf=np.datetime64(protocol["walk_forward_starts"][0])
    start,end=dates[0],dates[-1]
    for ax,y,color,name,bounds in zip(axes,[price,p,t],["#253f55","#087c77","#4967b2"],
                                      ["BTC · USD (log)",p_key,t_key],[None,(0,1),(-1,1)],strict=True):
        ax.axvspan(start,wf,color="#eaf0f4",alpha=.8)
        ax.axvspan(hold,end,color="#e5f4ef",alpha=.85)
        ax.plot(dates,y,color=color,lw=.85)
        if bounds:
            ax.set_ylim(*bounds)
            ax.axhline(sum(bounds)/2,color="#8898a4",lw=.7,linestyle="--")
        ax.grid(axis="y",alpha=.18)
        ax.set_xlim(start,end)
        ax.set_title(name,loc="left",fontsize=9,color="#2d465b",fontweight="bold")
        ax.tick_params(colors="#4a5f71",labelsize=8,length=2)
        ax.spines[["top","right","left"]].set_visible(False)
        ax.spines["bottom"].set_color("#ccd9e3")
    ax0.set_yscale("log")
    for ax in axes[:-1]:
        ax.tick_params(labelbottom=False)
    track=fig.add_subplot(grid[:,1])
    ok=np.isfinite(p)&np.isfinite(t)
    track.plot(p[ok],t[ok],color="#a6bbcc",lw=.45,alpha=.55)
    recent=ok & (dates>=end-90)
    track.plot(p[recent],t[recent],color="#087c77",lw=1.25,label="Last 90 days")
    latest=result["latest"]
    track.scatter(latest["P"],latest["T"],s=49,color="#ca6b38",edgecolor="white",linewidth=1,zorder=3,label="Latest")
    track.set(xlim=(0,1),ylim=(-1,1),xticks=[0,.25,.5,.75,1],yticks=[-1,-.5,0,.5,1],
              xlabel="P  |  high to low market position",ylabel="T  |  falling to rising")
    track.grid(alpha=.19)
    track.tick_params(colors="#4a5f71",labelsize=8)
    track.set_title("P × T PATH",loc="left",fontsize=9,color="#2d465b",fontweight="bold")
    track.legend(loc="upper right",frameon=False,fontsize=8)
    track.spines[["top","right"]].set_visible(False)
    track.spines[["left","bottom"]].set_color("#ccd9e3")
    buf=BytesIO()
    fig.savefig(buf,format="png",dpi=145)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def delta(row):
    value,baseline=row["effect"],row.get("baseline_loss")
    return f"{value/baseline:+.2%}" if value is not None and baseline else "—"


def verdicts(result):
    models=[row for m in result["models"] for row in m["comparisons"]]
    interaction=[row for row in models if row["model"]=="M4"]
    passes=[r for r in result["screen"] if r["holdout"]["adjusted_p"] is not None
            and r["holdout"]["adjusted_p"] <= .05]
    winner=next(r for r in models if r["id"]=="180/mae/M3-M1")
    d30,d180=[next(r for r in result["surface"] if r["h"]==h and r["scope"]=="walk_forward")
              for h in (30,180)]
    return passes,interaction,winner,d30,d180


def ledger(run,result):
    passed,interaction,winner,d30,d180=verdicts(result)
    mae30=next(row for model in result["models"] for row in model["comparisons"]
               if row["id"]=="30/mae/M3-M1")
    coverage=result["coverage"]
    source=result["source_audit"]
    latest=result["latest"]
    body=f"""# 加密市场位置 × 趋势研究账本

{result['id']} · 2026-12-10 · M0、M1、M2 已执行，M3 完成试探性验证。

## 结论与处置

- **H1 位置**。六种位置定义都保留原始结果。全部位置和趋势单因子检验合计 162 项，Holm 校正后通过 {len(passed)} 项。本轮未确认位置对收益或风险的稳定解释力。
- **H2 趋势**。180 日最大不利波动上，加入趋势项的 M3 相对仅位置的 M1 在滚动窗降低了 {delta(winner['holdout'])} 的误差（Holm p = {winner['holdout']['adjusted_p']:.3f}）。历史留出增量为 {delta(winner['historical_holdout'])}，滚动窗的分离标签区间仅 {winner['holdout']['nonoverlapping_n']} 个。保留为探索线索。
- **30 日复验线索**。M3−M1 的风险误差增量在 {mae30['positive_fold_n']}／{mae30['eligible_fold_n']} 个有效滚动折为正，合计 {delta(mae30['holdout'])}（Holm p = {mae30['holdout']['adjusted_p']:.3f}），历史留出增量为 {delta(mae30['historical_holdout'])}。以此登记下一轮的主对照。
- **H3/H5 交互与增量**。M4 相对 M3 的 {len(interaction)} 项比较中，通过预注册门槛 {sum(r['gate']['passed'] for r in interaction)} 项。6 个期限的收益误差均上升。短期可以继续核验统计关系，现有证据不足以冻结二维模型。
- **样本支持**。30 日滚动样本 {d30['total']['n']:,} 个日原点，仅 {d30['total']['separated']} 个互不重叠标签区间，16 格中 {d30['supported_multi_cycle_cells']} 格达跨周期门槛。180 日为 {d180['total']['n']:,} 个日原点、{d180['total']['separated']} 个分离区间及 {d180['supported_multi_cycle_cells']} 格。分离区间仍可能有经济上的序列依赖。
- **最近观测**。UTC 日线 {latest['date']} 的参考收盘价为 US${latest['price']:,.2f}，P = {latest['P']:.4f}，T = {latest['T']:.5f}。T 接近 −0.50 分箱边界。

## 数据、计算与证据

| 序列 | 首个 UTC 日线 | 最后 UTC 日线 | 日观测 | 内部缺口 |
| --- | --- | --- | ---: | ---: |
"""
    for key,c in coverage.items():
        body+=f"| {key} | {c.get('first','—')} | {c.get('last','—')} | {c.get('n',0):,} | {c.get('internal_gaps',0)} |\n"
    strict="、".join(f"{x['asset']} {x['present']}" for x in source["strict_coverage"])
    body+=f"""
BTC 使用 Coin Metrics 的 PriceUSD 整段快照。与本地留存快照重叠 {source['reference'].get('overlap_n',0):,} 日，发现 {source['reference'].get('changed_n',0)} 日有数值修订。共同窗以 Binance 实际现货为主，四腿 HYPE 使用 Hyperliquid HYPE/USDC。跨 USDT／USDC 篮子按固定等权诊断，尚无稳定币基差、费用或成交估计。

本地行情接口的 strict 时点覆盖为 {strict}，本轮所有估计均按归档证据登记。初始训练、滚动验证和末段历史留出分别展示。未见前瞻样本数为 0。BTC／ETH 共同缺口由行情质量门控保留。

逐日保存价格、前序训练拟合的对数趋势及支撑、斜率、标准化中心及标准差、全部 9 个因子的原始值和映射值。四次历史截断复算、一处孔洞测试、13 倍尺度检验、趋势线／支撑／标准化独立复算与训练标签隔离均通过。统计区间使用 HAC 与按折循环区块自助法。结果记录两侧、边界邻域、减半周期和最大贡献区块撤销情况。

复用 QuantSaaS 数据中心的只读 Factor Hub 行情接口，以及既有因子研究的 HAC、Holm、秩统计、非重叠原点和等权篮子。公共 UTC 时钟下，诊断收益从信号日后的首个完整收盘开始，持有区间为 h 日。Z2 的正式比较需要其原生 UTC 20:00 路径。

| 产物 | SHA-256 |
| --- | --- |
| [冻结协议](protocol.json) | {result['protocol_sha256']} |
| [行情输入快照](inputs.json) | {result['inputs_sha256']} |
| [逐日因子](daily_factors.csv) | {result['daily_factors_sha256']} |
| [完整研究结果](results.json) | {sha((run/'results.json').read_bytes())} |

[HTML 研究报告](report.html) · [Coin Metrics 价格定义](https://coverage.coinmetrics.io/asset-metrics/PriceUSD) · [Binance 公共行情数据](https://github.com/binance/binance-public-data) · [Hyperliquid 现货标的与日线接口](https://hyperliquid.gitbook.io/Hyperliquid-docs/for-developers/api/info-endpoint)

## 下一轮实验计划

1. **优先检查 30 日下行风险。** 沿用 P-C、T-A 和六个期限。将 30 日 MAE 的 M3−M1 登记为新的主对照，保留 M2、M0 和 M4。在 BTC 现货独立复验，并跟踪 180 日 MAE 线索的后续成熟。分别冻结归档与严格采集输入。
2. **复验样本密度和增量。** 在相同坐标上核对 4×4 格、两轴阈值邻域、减半周期、最大贡献区块撤销和前后折差异。边角长期缺样时，可预注册较粗分辨率作为独立实验，沿用隔离、Holm 及最低事件门槛。跨周期支持与 M4−M3 增量同时达标后，再评估低自由度二维样条或收缩曲面。
3. **安排真正前瞻验证。** 给通过复验的简单候选单独冻结首个捕获日、抓取时刻、数据修订、预测收据、标签成熟和停止条件。若低复杂度对照仍占优，保留单维或可加结论，停止扩展因子集。
4. **保留后续验收次序。** 二维规律达标后推导仓位，冻结风险偏好、成本、延迟及敞口，再评估风险修饰、固定分腿和 JM8／Z2 的同风险及同平均名义比较。
"""
    atomic_write(run/"ledger.md",body.encode())


def html_report(run,result,protocol):
    _,interaction,winner,d30,_=verdicts(result)
    c=result["coverage"]
    source=result["source_audit"]
    reference=source["reference"]
    latest=result["latest"]
    rows="".join(f"<tr><th scope='row'>{escape(key)}</th><td>{value.get('first','—')}</td>"
                 f"<td>{value.get('last','—')}</td><td>{value.get('n',0):,}</td><td>{value.get('internal_gaps',0)}</td></tr>"
                 for key,value in c.items())
    strict="、".join(f"{x['asset']} {x['present']}" for x in source["strict_coverage"])
    audit=f"""<div class="scroll"><table><thead><tr><th>行情</th><th>首日</th><th>末日</th><th>日线数</th><th>内部缺口</th></tr></thead><tbody>{rows}</tbody></table></div>
<ol><li>BTC 长窗使用 Coin Metrics PriceUSD。与本地旧快照重合 {reference.get('overlap_n',0):,} 日，数值修订 {reference.get('changed_n',0)} 日。留存完整 API 分页及输入哈希。</li>
<li>Binance 现货通过 Factor Hub 只读归档并复核官方 REST 尾段重叠 K 线。HYPE/USDC 从 Hyperliquid 现货首个完整日线起。跨稳定币篮子采用等权价格诊断。</li>
<li>读取已完成日线，研究信息截止次日 00:15 UTC，标签从下一日线收盘开始。训练标签净化后再隔离 h 日。长线拟合、支撑线与标准化均复算历史前缀，缺口保持空值。</li>
<li>真实时点冻结的本地覆盖为 {strict}。全部检验使用归档历史，真正前瞻样本数为 0。</li></ol>
<p class="caption">数据来源 <a href="https://coverage.coinmetrics.io/asset-metrics/PriceUSD">Coin Metrics PriceUSD</a> ·
<a href="https://github.com/binance/binance-public-data">Binance 公共数据</a> ·
<a href="https://hyperliquid.gitbook.io/Hyperliquid-docs/for-developers/api/info-endpoint">Hyperliquid 现货与 K 线接口</a></p>"""
    names=["长期趋势残差","残差历史标准化","周期支撑距离","365 日均线偏离","730 日区间位置","730 日回撤",
           "多周期动量","快慢均线趋势","局部趋势斜率"]
    factors=[dict(id=r["id"],name=r["id"].split("@")[0]+" · "+name)
             for r,name in zip(protocol["positions"]+protocol["trends"],names,strict=True)]
    keys=["latest","surface","curves","screen","models","transfer","cycle_labels"]
    payload={**{k:result[k] for k in keys}, "factors":factors,
             "protocol":{k:protocol[k] for k in ("horizons","primary_pair")},
             "criteria":dict(holm="Holm",bootstrap="区块区间",separated="分离样本",folds="逐折方向",
                           cycles="跨周期",historical_holdout="历史留出",leave_largest="撤销最大贡献",surface="区域支持")}
    template=Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    values=dict(FIG=figure(run,result,protocol),AUDIT=audit,BTC_N=f"{c['BTC-REF']['n']:,}",
                PASSES=f"{sum(r['gate']['passed'] for r in interaction)} / {len(interaction)}",
                N30=str(d30["total"]["separated"]),LATEST=f"{latest['date']} UTC 日线，P = {latest['P']:.4f}，T = {latest['T']:.5f}",
                MAE_WF=delta(winner["holdout"]),MAE_HOLD=delta(winner["historical_holdout"]),
                DATA=json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c"))
    for key,value in values.items():
        template=template.replace("@@"+key+"@@",value)
    atomic_write(run/"report.html",template.encode())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    run=parser.parse_args().run
    protocol=json.loads((run/"protocol.json").read_bytes())
    result=json.loads((run/"results.json").read_bytes())
    for key,file in [("protocol","protocol.json"),("inputs","inputs.json"),("daily_factors","daily_factors.csv")]:
        if sha((run/file).read_bytes())!=result[key+"_sha256"]:
            raise ValueError(f"evidence digest mismatch: {file}")
    for name,hash_value in result["source_audit"]["raw_evidence"].items():
        path=run/"raw"/name
        if path.exists() and sha(path.read_bytes())!=hash_value:
            raise ValueError(f"raw data digest mismatch: {name}")
    ledger(run,result)
    html_report(run,result,protocol)


if __name__=="__main__":
    main()
