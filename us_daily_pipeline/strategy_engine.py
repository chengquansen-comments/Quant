"""Strict original-MD evidence extractors; no fabricated executable rules."""
import csv
import pathlib
import indicators

MANUAL={
"01_sepa":"需营收、净利增长及机构建仓证据；原文未给量化门槛、枢轴或突破确认。",
"02_price_action":"需订单流、支撑阻力、BoS及流动性猎取确认；原文未给结构判定算法。",
"04_ema":"原文给EMA20/50/100/200示例，但“完美发散”“回调至EMA20”未给容差或触发价；RSI/MACD确认也未量化。",
"05_wyckoff":"Spring、JAC与四阶段结构需要确认；原文未给自动识别算法。",
"06_macd_divergence":"价格/MACD背离、零轴附近二次交叉及结构确认均缺少具体枢轴和附近范围定义。",
"07_bollinger_squeeze":"“极度收窄”“放量”未给阈值，布林周期和标准差参数未给。",
"08_fibonacci":"0.5/0.618/0.786为原文示例，但趋势起止点、K线确认未量化。",
"09_macd_rsi":"RSI超买超卖边界、MACD周期及同向交叉时间窗口未定义。",
"10_mean_reversion":"原文仅举2倍标准差示例；均线周期、网格、总仓位上限、强平线未定义，禁止自动交易。",
}

def load_bars(path):
    with pathlib.Path(path).open(newline="",encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    return [{"date":r["date"],"open":float(r["open"]),"high":float(r["high"]),
             "low":float(r["low"]),"close":float(r["close"]),"volume":float(r["volume"])}
            for r in rows]

def observe_turtle(rows):
    """Prior N *completed* sessions' highs/lows. Observations are not fills."""
    highs=[r["high"] for r in rows]
    lows=[r["low"] for r in rows]
    prior20=indicators.previous_high(highs,20)[-1]
    prior55=indicators.previous_high(highs,55)[-1]
    exit10=indicators.previous_low(lows,10)[-1]
    exit20=indicators.previous_low(lows,20)[-1]
    today=rows[-1]
    if None in (prior20,prior55,exit10,exit20):
        return {"status":"INSUFFICIENT_DATA"}
    return {"status":"OBSERVATION_ONLY","breakout_20_high_crossed":today["high"]>prior20,
            "breakout_55_high_crossed":today["high"]>prior55,
            "reverse_10_low_crossed":today["low"]<exit10,
            "reverse_20_low_crossed":today["low"]<exit20,
            "prior_20_high":prior20,"prior_55_high":prior55,
            "prior_10_low":exit10,"prior_20_low":exit20,
            "note":"仅日K触价事实；盘中先后、实际成交、System1上一突破过滤、止损仓位均未定义，不能推导完整交易。" }

def analyze(spec,rows):
    common={"strategy_id":spec["id"],"strategy_name":spec["name"],
            "symbol":None,"date":rows[-1]["date"],"tradable":False,
            "entry":None,"exit":None,"stop":None,
            "source_section":spec["source_section"],"source_quote":spec["source_quote"]}
    if spec["id"]=="03_turtle":
        evidence=observe_turtle(rows)
        common.update({"status":"PRICE_OBSERVATION_ONLY","evidence":evidence,
                       "reason":"原文20/55入场与10/20退出价位已计算；缺少完整交易执行细则"})
    else:
        common.update({"status":"MANUAL_CONFIRMATION_REQUIRED","evidence":{},
                       "reason":MANUAL[spec["id"]]})
    return common
