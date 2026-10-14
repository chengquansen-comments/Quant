#!/usr/bin/env python3
"""Render ONLY the original Bitlanglang MD strategy daily structure.

Source-of-truth semantics: P5_ORIGINAL_MD_SEMANTIC_SPEC.md and the existing
original_md_report.py; no novel technical indicators, buy setups or signals.
OKX-native data is explicitly a UTC-close research proxy, not rolling ticker.
"""
from __future__ import annotations
import datetime as dt

SOURCE="Bit浪浪4000万交易系统核心逻辑拆解_完整版(2).md"

def state(v):
    return {"PASS":"通过","FAIL":"不通过","INSUFFICIENT":"证据不足"}.get(v,"未验证")

def f(v,unit="%",signed=True):
    if v is None:return "未验证"
    return (f"{v:+.2f}" if signed else f"{v:.2f}")+unit

def render(result):
    if result.get("status")!="OKX_SHADOW_RESEARCH_ONLY":
        return ("# Bit浪浪山寨行情日报｜数据未通过验收\n\n"
                "**FAIL_CLOSED｜不生成市场季节、龙头和交易信号。**\n\n"
                "原因："+str(result.get("error","unknown"))+"\n")
    d=result["native_data"]
    top=d["top10"]
    if len(top)!=10 or len({x["symbol"] for x in top})!=10:
        raise ValueError("ORIGINAL_TOP10_MUST_REMAIN_IMMUTABLE")
    season=d["market_season_original_md"]
    aux=d["market_season"]
    m=season["metrics"]
    if not isinstance(season.get("new_long_permission"),bool):
        raise ValueError("ORIGINAL_MD_SEASON_PERMISSION_MISSING")
    if season["stage"]=="SPRING_SUMMER_RESEARCH_PROXY":
        market="春夏研究代理通过，但山寨突破后的持续性尚未得到完整验证"
    elif season["stage"]=="AUTUMN_COOLING_OR_WINTER_TRANSITION":
        market="偏秋季降温／存在转冬风险（非原文量化定性结论）"
    elif season["stage"]=="WINTER_DEFENSIVE_PROXY":
        market="偏冬季防守（研究代理，非原文量化定性结论）"
    else:
        market="春夏未确认，防守观察"
    when=dt.datetime.fromisoformat(result["observed_at_utc"]).astimezone(
        dt.timezone(dt.timedelta(hours=8)))
    lines=[
        f"# Bit浪浪山寨行情日报｜{when:%Y-%m-%d}",
        "",
        f"**策略来源：** `{SOURCE}`；**行情：** OKX 原生现货＋永续公开数据，采集 {when:%Y-%m-%d %H:%M} 北京时间；"
        f"榜单为 **{d['date_utc']} UTC完整日K收盘对收盘涨幅**，不是原文盘中滚动24小时热度榜。",
        "",
        "**今日执行结论：NO NEW LONG｜没有经过完整确认的原文开仓条件。**",
        "",
        "## 一、看温度｜先判断BTC与山寨市场四季",
        "",
        f"**市场：{market}。** 春夏开新多头的BTC冻结P2研究许可："
        f"**{'通过' if season['new_long_permission'] else '未通过'}**；"
        "原MD要求BTC突破、山寨跟涨能站稳、拉升后是否迅速跌回，不能只靠均线或涨幅定季节。",
        "",
        f"- BTC 最近完整日K收盘：**{f(m.get('BTC_last_close'),' USDT',False)}**；"
        f"近7日 **{f(m.get('BTC_7d_pct'))}**，近30日 **{f(m.get('BTC_30d_pct'))}**；"
        f"20日均价 **{f(m.get('BTC_20d_mean'),' USDT',False)}**。",
        f"- BTC 近期14日突破／延续代理：**{'通过' if season['P2_btc_wave_pass'] else '未通过'}**；"
        f"最近可识别突破日：{season.get('btc_wave_date') or '最近30日未识别'}。",
        f"- ETH 近7日：**{f(m.get('ETH_7d_pct'))}**；"
        f"OKX 山寨币当日上涨广度：**{aux['alt_1d_up_fraction']*100:.2f}%**；"
        f"连续两日上涨比例：**{aux['alt_two_consecutive_up_days_fraction']*100:.2f}%**。",
        f"- 山寨币当日下跌占比：**{aux['alt_1d_down_fraction']*100:.2f}%**；"
        "这些是涨跌广度证据，**不能替代**突破后能否站稳的逐币复核。",
        "",
        "**口径：** 春夏/秋冬是原文定性判断；上述均线、突破窗口和广度阈值属于研究代理。"
        "四季数值模型不作为独立开仓许可，不把研究性冬季标签冒充原作者原文公式。",
        "",
        "## 二、选龙头｜当时涨幅前十与三项硬指标",
        "",
        f"OKX USDT现货交易对 **{d['spot_usdt_symbols']}**；"
        f"具有连续两根已收盘UTC日K的山寨币 **{d['rankable_closed_two_day_alts']}**。"
        "**严格保留原榜前十，不用第11名递补历史不足的币。**",
        "",
        "| 排名 | 原榜币种 | UTC日涨幅 | ①两周盘整＋上方空间 | ②随BTC第一波放量 | ③BTC回调抗跌 | 独立三项 |",
        "|---:|---|---:|---|---|---|---|",
    ]
    all3=[]
    for x in top:
        h=x.get("hard_gates_independent",{})
        if not all(k in h for k in ("hard1","hard2","hard3","all_three")):
            raise ValueError("MISSING_INDEPENDENT_THREE_HARD_GATES")
        if h["all_three"]:all3.append(x["symbol"])
        status="三项代理通过；仍禁直接开仓" if h["all_three"] else (
            "历史不足" if "INSUFFICIENT" in (h["hard1"],h["hard2"],h["hard3"]) else "未同时通过")
        lines.append(
            f"| {x['rank']} | {x['native_spot_id']} | {f(x['day_change_pct'])} | "
            f"{state(h['hard1'])} | {state(h['hard2'])} | {state(h['hard3'])} | {status} |")
    lines+=["",
        f"**三项研究代理同时通过：{len(all3)}只**"
        +("（"+", ".join(all3)+"）" if all3 else "。")
        +" 注意：三项币种结构必须与大盘春夏许可**分别**判断；"
        "冻结P2原有综合qualified字段已包含市场温度，不能用它冒充独立三项。",
        "",
        "### 龙头结构证据（仅基于已收盘历史）",""]
    for x in top:
        h=x["hard_gates_independent"]
        if h["hard1"]=="INSUFFICIENT":
            lines.append(f"- **{x['native_spot_id']}**：完整连续90日历史不足；三项不做通过判断。")
            continue
        bx=h.get("hard1_box")
        overhead=h.get("hard1_overhead") or {}
        wave=h.get("hard2_evidence") or {}
        box=(f"14日箱体宽{bx['box_width_pct']:.2f}%，突破于{bx['breakout_day_utc']}"
             if bx else "近60日未识别合格两周箱体突破")
        room=("90日内无已确认上方压力" if overhead.get("no_overhead_within_90d")
              else f"距最近确认压力{f(overhead.get('upside_distance_pct'))}")
        w=(f"BTC首波{wave['wave_date']}，同期量比最高{f(wave.get('strongest_alt_volume_ratio'),'倍',False)}"
           if wave.get("wave_date") else "最近30日未识别可证BTC首波")
        anti=f"BTC下跌日{h['hard3_btc_down_days']}个，相对收益中位数{f(h.get('hard3_median_relative_pct'),'个百分点')}"
        lines.append(f"- **{x['native_spot_id']}**：①{box}，{room}；②{w}；③{anti}。")
    lines+=["",
        "**研究代理与原文必须区分：** 35%箱体宽度、8%阻力距离、1.2倍首波量比及近14日相对抗跌"
        "属于既有P2量化代理；原文未指定这些统一阈值。原文买点一明确的3倍量要求不能被1.2倍代理替代。",
        "",
        "## 三、持续观察池｜4—8只真正龙头",
        "",
        "**当前存活现货池的31日研究性观察池回放**（原文4—8只上限，30日保留为P2研究代理）。"
        "原榜前十不是观察池，更不是10个买入标的。",
        "",
    ]
    active=d.get("active_spot_watchlist_30d",{})
    if active.get("complete") and active.get("replayed_utc_days")==31:
        chosen=active.get("latest_watchlist",[])
        lines.append(f"**研究回放：** {active['start_date_utc']} 至 {active['end_date_utc']}，"
                     f"逐日回放 **{active['replayed_utc_days']}** 个UTC已收盘日。")
        if chosen:
            lines.append("| 观察币种 | 最初入池日 | 入池时涨幅名次 | 最新榜单是否在前十 |")
            lines.append("|---|---|---:|---|")
            current={x['symbol'] for x in top}
            for item in chosen:
                sym=item["symbol"]
                lines.append(f"| {sym} | {item['admission_day']} | "
                             f"{item['rank_at_admission']} | {'是' if sym in current else '否'} |")
        else:
            lines.append("**当前研究观察池为空。** 不将未通过原规则代理的热榜币强行入池。")
    else:
        lines.append("**观察池研究回放证据不足，未通过31日预热。** "
                     +str(active.get("reason","unknown")))
    lines.extend([
        "",
        "**重要限制：** 仅回放采集时仍在OKX挂牌的现货币，已下架币种缺席，"
        "**存在幸存者偏差，不等同完整历史时点全市场观察池**。"
        "入池资格沿用冻结P2（含当时市场温度研究许可）；"
        "即使研究观察池有币，也**不构成可以交易的信号**。",
        "",
        "## 四、定位置｜原文三个顺势买点",
        "",
        "| 买点 | 原文要求 | 本次核验 |",
        "|---|---|---|",
        "| **买点一：启动位** | 至少14日盘整；突破量≥此前7日均量3倍；"
        "突破后回踩距箱顶3%以内／跌回箱体内再企稳 | **P1逐币量比／历史箱体／回踩研究状态详见下表；企稳未独立验证，不追涨** |",
        "| **买点二：第一次／第二次小分歧** | 龙头主升浪中的第一次或第二次小回调低点企稳；"
        "**第三次不做** | **P1按冻结P4代理计算事件编号，非原文客观形态真值；第三次代理事件禁止** |",
        "| **买点三：二波箱体** | 大分歧形成新箱体，第二次冲顶失败，"
        "回踩箱体下方1/3且不破前低 | **P1仅标注历史双高点与下三分之一研究证据；真实大分歧新箱体尚未独立证实** |",
        "",
        "**高难度接针不并入上述三个常规买点。** 它需要实体支撑、第一波和上方空间三条件单独确认。",
        "",
    ])
    buy_points=d.get("three_buy_points_research",{})
    if buy_points:
        lines += [
            "**P1 逐币买点状态（研究候选，非原文最终确认）**",
            "",
            "| 观察币 | 买点一·放量突破回踩 | 买点二·首次/二次分歧 | 买点三·二波箱体 |",
            "|---|---|---|---|",
        ]
        for sym, evidence in buy_points.items():
            stages=evidence.get("states",[])
            if len(stages)==3:
                stages_text=[x["state"]+" / "+x["reason"] for x in stages]
            else:
                stages_text=["证据不足 / "+evidence.get("reason","unknown")]*3
            lines.append("| "+sym+" | "+" | ".join(stages_text)+" |")
        lines += [
            "",
            "**口径提示：** 买点一含原文明确的3倍量与回踩3%；日线企稳代理仍待独立5分钟确认。"
            "买点二的3%/15%/98%及买点三的20日区间、近顶3%是冻结P2/P4研究代理，"
            "**不是原MD数值**。买点二P5结构修正曾被历史检验否决；"
            "**买点三的大分歧新箱体属性尚未独立证实**。全部状态仅研究，NO TRADE。",
            "",
        ]
    else:
        lines += ["**P1买点状态未采集或缺少历史证据，全部待确认。**", ""]
    five_info=result.get("btc_swap_5m_and_mark",{})
    if five_info.get("status")=="SKIPPED_NO_ELIGIBLE_ALT":
        five_evidence=(
            "**未发现同时满足春夏许可及最新完整日线三项硬指标的山寨币，"
            "本次未发起任何5分钟成交K线或Mark API请求（0次）。**"
            "独立5分钟任务按同一规则跳过；0个已验证可执行买点。")
    elif five_info.get("status")=="DELEGATED_TO_QUALIFIED_ALT_5M_OBSERVER":
        five_evidence=(
            "**日线任务不提取任何5分钟行情（0次请求）。**"
            "合格山寨币交由独立5分钟工作流逐币确认成交K线与Mark；"
            "尚未取得独立工作流结果之前不能声称出现入场信号。")
    else:
        five_evidence=(
            f"本次仅有BTC永续成交K线与Mark Price一致的"
            f" **{five_info.get('aligned_bars',0)}** 根5分钟历史证据；"
            "**候选山寨的5分钟入场确认须独立核验。**"
            "日线报告不生成任何入场价、止损价、止盈价和杠杆。")
    lines += [
        "## 五、5分钟入场确认、Mark止损和两档止盈",
        "",
        "原文严格顺序：**5分钟局部低点 → 连续3根5分钟K线不创新低 →"
        " 独立的下一根阳线收盘高于前一根K线最高价**。不能把反弹阳线直接当作确认。",
        "",
        five_evidence,
        "",
        "仅当所有入场条件成立时：止损设在5分钟拐点低点下方**0.5%—1%**，"
        "使用**同交易所同合约Mark Price**触发；山寨杠杆不高于"
        "**min(10%÷入场至止损距离, 5倍)**；"
        "两档止盈来自当时已确认的历史压力位，平均盈亏比**至少3:1**；"
        "第一档平一半，余仓止损抬至保本。",
        "",
        "## 六、资金三分法与交易纪律",
        "",
        "总资金分三份：**一份作为唯一合约保证金，另两份留在外部现货／冷钱包**；"
        "同一时间只持有一笔龙头多单。"
        "单笔盈利划出、亏损从外部补足，**总资产翻倍才提高单份资金档位**，"
        "不因每笔盈亏自动复利。杠杆和强平可能导致超出计划止损的损失。",
        "",
        "## 七、今日行动与数据边界",
        "",
        f"**NO NEW LONG｜春夏研究许可{'通过' if season['new_long_permission'] else '未通过'}；三类买点、5分钟确认及候选合约Mark证据仍未闭环。**",
        "",
        "- 原榜为OKX **UTC日线收盘到收盘涨幅**，不是盘中滚动24小时ticker，不能冒称完全复现原文当时热度榜。",
        "- 仅使用OKX原生现货及永续数据；BTC合约Funding已读取，但未核算任何山寨币模拟持仓的实际资金费率。",
        "- 原Binance模拟账本继续HALTED；OKX尚无独立可交易模拟账本，也没有真实订单。",
        "- 研究代理的四季阈值、30日观察池保留、3%—15%小分歧阈值和两日新高规则**都不是原文硬条件**，不得加入原文买点。",
        "",
        f"> 来源：OKX公开行情；采集：{result['observed_at_utc']} UTC；"
        "独立影子研究、非交易指令。"]
    return "\n".join(lines)+"\n"
