from update import read,put
from pathlib import Path
import csv
def register():
    app=read("application.json")
    app["historical_limited"]=[]
    results=read("r267/results.json")
    with open("r268/stress.csv") as f:
        recent=list(csv.DictReader(f))
    for k,title,target,impact,warning in [
        ("z","BTC 与 ETH 次日同步度","每个 UTC 日内，两个合约各取 288 个同步五分钟对数变化 x、y。ρ 为交叉乘积和除以两组平方和平方根的乘积，不去均值。预测 z = atanh(ρ) 的条件均值。","固定市场输入，周六比周一至周五平均低 0.111–0.138 个 Fisher 单位，周日高 0.002–0.012。二元周末项掩盖了差别。","近期仍有改善，但换成十五分钟采样后，完整星期 C 的改善只剩 2.05%，去最佳七日反向。"),
        ("q","BTC 相对 ETH 的次日波动","每个 UTC 日内，两个合约各取 288 个同步五分钟对数变化 x、y。预测 q = ln√Σ(x−y)² 的条件均值。","固定市场输入，完整星期 C 的周六典型相对波动约为工作日的 74%–79%，周日约 88%–91%。典型值为对数尺度取指数。","近期完整星期 C 去最佳七日转负，平均绝对误差也变差。周末版 C 的近期主指标为负。")]:
        parts=[f"# CO-RISK 1.1 · {title}","","**HISTORICAL_LIMITED · 历史研究受限 · 当前读数 UNKNOWN**","",warning,"",
            "## 预测量与使用边界","",target,"",
            "BTCUSDT、ETHUSDT 的 Binance USDⓈ-M 标记价格。完整 UTC 日后估计下一日，不使用未来分钟。缺腿、缺分钟或实际到达时刻未核时不提供实时读数。同步与相对波动不能预测谁会跑赢，不能用来推断交易收益或降低保证金。","",
            "S 用目标当日值及 7、30 日均值。C 再加入另一目标和两币 log RV 的同类三组特征。按季度扩窗，训练标签须严格早于季度初，至少 500 行。标准化后裁至 ±5，岭惩罚 10。full 使用目标日七个星期指示，weekend 只标周六日。","",impact,"",
            "## 后段检验","",
            "2024-01-01 至 2026-10-20 共 962 个历史原点，276 个目标周末。对原 S、C 计算 MSE 降幅，正值为改善。删段为去最有利两个不相交的 28 行区块。延迟版各 962 行，与主版交集 960 行。","",
            "|版本与对手|原 MSE|扩展 MSE|改善|删段|滞后一日|最大调整 p|近期 52 日|近期删最佳七日|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for tag in ["full","weekend"]:
            key=k+"-"+tag
            v=results[key]
            card=f"cards/CO-RISK-{k.upper()}.md"
            app["historical_limited"].append(dict(id="CO-RISK-"+key,asset="BTCETHUSDT",status=v["status"],version="1.1",reading="UNKNOWN",card=card))
            for m in ["S","C"]:
                u=v["tests"][m+"_28"]
                p=max(u["adjusted"],v["tests"][m+"_84"]["adjusted"])
                row=next(e for e in recent if e["model"]==m and e["target"]==k and e["version"]==tag and e["lag"]=="0")
                parts.append(f'|{tag} · {m}|{v["loss"][m]:.6f}|{v["loss"][m+tag]:.6f}|{u["skill"]:.2%}|{u["drop"]:.2%}|{u["lag_skill"]:.2%}|{p:.4f}|{float(row["gain"]):.2%}|{float(row["omit7"]):.2%}|')
        parts+=["","发现期只有 2022、2023 两个评分年份，低于三年门槛。后段独立实现通过冻结的条件，但仍是同一星期机制的历史证据。近期目标日为 2026-10-22 至 12-12，沿用季初参数。独立前瞻已评分 0，无 L3，不进入应用候选。","",
            "[冻结协议](../freeze267.md) · [后段](../r267/results.json) · [独立复核](../r267/independent.json) · [精度](../r267/precision.json) · [近期压力](../r268/stress.csv) · [采样压力](../r268/measurement.csv) · [同日对照](../r269/common.csv) · [星期效应](../r269/weekday.csv)"]
        parts+=["","[测量与来源](../r270/state.md) · [星期贡献](../r273/state.md) · [前置记录](../r272/state.md)","",
            "完整星期 C 相对周末二分在原段多改善 5.71%，去掉周六后只剩 1.25%。" if k=="z" else
            "完整星期 C 相对周末二分在原段多改善 6.63%，去掉周六后为 4.45%。[拆分两腿与同步度](../r271/state.md)时，同步项在间接合成中反向增加误差。"]
        parts+=["","[Bitstamp 美元十五分钟检验](../r280/state.md)的近期两项 MAE 均恶化，去最佳七日后 MSE 的改善都反向。"]
        if k=="q":
            parts+=["","[ETH/BTC 直接报价](../r278/state.md)在最近 52 天改善 1.58%，限定每五分钟均有成交的 33 日却恶化 10.91%。[筛选](../r282/state.md)使用事后信息，不能提前判定。"]
        Path(card).write_text("\n".join(parts)+"\n",encoding="utf8")
    put("application.json",app)
if __name__=="__main__":register()
