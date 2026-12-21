"""Bind reviewed source passages to declared FactorHub hypotheses and verified counts."""
import argparse
import json
from pathlib import Path
from audit import HERE, ROOT, P, digest, check

# Each pair of references is (zero-based card, zero-based evidence point) in the pinned libraries.
NOTES = [
    ("三日上涨广度","过去三日上涨的资产数 ÷ 3","篮子收盘","参与范围",
     "Cowen 区分市场整体与个别赢家。Bit 浪浪案例用市场阶段决定何时寻找龙头。这里用上涨家数表示参与范围。",
     "仅有三只资产，取值只有四档。与 BTC 单资产涨跌比较，检查广度能否解释额外信息。",(10,1),(36,2)),
    ("三币同步性","三组资产对过去 21 日对数收益的 Pearson 相关系数均值","篮子收盘","分散风险",
     "将相对表现和风险集中问题转为同步性度量。高相关可以伴随上涨或下跌。",
     "先对照 3 日广度和已有周保护。历史低广度叠加高相关已有负面证据，不能沿用同一配方宣称新发现。",(11,1),(19,0)),
    ("相对 BTC 的十五日强弱","ln(Cᵢ,t / Cᵢ,t−15) − ln(CBTC,t / CBTC,t−15)","配对收盘","相对领先",
     "ETH/BTC 的变化可由同期对数收益之差表达。突破案例中按强弱筛选的思路可借鉴，比较基准固定为 BTC。",
     "ETH 和 SOL 使用永续标记价，含有基差变化。领先可能来自跌得较少。既有 15 日 BTC 倾斜方案在双成本下均落后。",(11,1),(3,0)),
    ("风险调整动量","21 日累计对数收益 ÷ (21 日样本日波动率 × √21)","单资产收盘","方向与幅度",
     "把动量除以自身波动尺度，核对高波动造成的表面强势。该值保留涨跌方向。",
     "与原始同期收益和相对 BTC 的强弱对照，极低波动时读数会放大。未扣无风险利率。",(12,0),(3,0)),
    ("前 55 日收盘突破距离","ln(当日收盘 ÷ 此前 55 个收盘价的最大值)","单资产收盘","越界位置",
     "用前一日已经确定的通道观察越界。它保留了趋势带和整理区交易中的位置概念。",
     "通道排除当天，使用收盘价。缺少开盘区间和成交量确认，无法还原盘中突破成交。比较假突破时要先冻结回落窗口。",(4,2),(3,1)),
    ("二十一日趋势效率","|Σr| ÷ Σ|r|，窗口 21 日","单资产收盘","路径曲折度",
     "考察同等位移下路径是否反复折返。效率越高，路径越单向。",
     "大跌也会带来高效率。保持此前涨幅和波动相近，比较有无效率条件时的后续路径。",(5,0),(10,1)),
    ("短长波动比","σ₂₁(t) ÷ σ₆₃(t) − 1","单资产收盘","相对收缩",
     "把 VCP 中波幅收紧的一个维度转成连续量，观察短窗口相对长窗口的波动变化。",
     "两个窗口重叠。缺少量缩、逐段回撤和前置趋势，不能将负值直接标为完整 VCP。",(12,0),(2,1)),
    ("五日波动变化","σ₂₁(t) ÷ σ₂₁(t−5) − 1","单资产收盘","重新扩张",
     "短长波动比可能仍低于零，但近五日波动已经抬头。这个指标用于识别两种状态的分歧。",
     "一次跳变或旧异常值离开窗口均可改变读数。需比较前通道突破条件单独使用时的表现。",(12,0),(27,1)),
    ("二十五日均线乖离","C(t) ÷ SMA₂₅(t) − 1","单资产收盘","偏离程度",
     "采用 BNF 案例的均线基准。Cowen 的公允价值偏离提供同类相对尺度的对照，但基准线来源不同。",
     "均线包含当天。负乖离可在趋势中持续扩大。需按趋势和波动分层，不移植日股行业阈值。",(3,1),(6,1)),
    ("单日下跌冲击","[此前 63 日日收益均值 − r(t)] ÷ 此前 63 日样本日波动率","单资产收盘","突发程度",
     "刻画当日跌幅相对于冲击发生前的异常程度。正值越大，下行冲击越强。",
     "低波动后的普通跌幅也可能得到高分。应对照同等乖离的缓跌样本，另检验后续继续下行。",(5,0),(7,1)),
    ("二十一日实现波动率","σ₂₁(t) × √365.25","单资产收盘","风险尺度",
     "以历史日收益的波动刻画单腿风险。Cowen 风险指标涉及多个输入，本项只取其中一个可观测维度。",
     "收盘波动不覆盖全部盘中风险。不能拿它复原 ATR 止损，也不能把年化波动直接当下跌概率。",(12,0),(34,1)),
    ("等权组合方差贡献","wᵢ(Σw)ᵢ ÷ (wᵀΣw)，Σ 为 63 日简单收益的样本协方差矩阵","三币收盘与固定等权","风险集中",
     "把资金份额与实际风险份额分开。这里的每条腿权重均为三分之一，允许贡献为负。",
     "这是一项等权参考诊断。实际策略持仓、现金与杠杆会改变贡献。缺少阈值两侧支持时应先保留连续指标。",(16,2),(19,0)),
]

GAPS = [
    ("市场状态","美国净流动性","美联储总资产、财政部一般账户、逆回购和各自的公布及修订时点。不能用观测日回填当时可见值。",0,8,0),
    ("相对强度","剔除稳定币后的 BTC 市占率","需要逐日币种集合、市值、稳定币清单与退市记录，三币价格不足以还原分母。",0,10,2),
    ("趋势突破","20 周 SMA 与 21 周 EMA 支撑带","需先明确周界、交易日历和 EMA 初值，只能在完整周结束后供日线参考。55 日通道无法替代原带。",0,4,0),
    ("波动收缩","含成交量的 VCP","需要同一时钟下的价量、当时可确认的波段低点及逐段收缩定义。单一波动比仅描述波幅。",1,27,1),
    ("均值回归","价值区与订单吸收","需要成交量在各价位的分布和主动成交方向。日线收盘无法恢复逐笔顺序，盘中触发也不符合 Z2 的决策时钟。",1,9,1),
    ("风险预算","Cowen 综合风险与动态定投","缺少价格、社交、链上的完整历史版本及权重。动态定投是决策规则，0.4 与 0.6 是节目示例。",0,15,1),
]


def make_map(cowen, lab):
    libs = []
    for path,expected in zip((cowen,lab),P["library_hashes"]):
        check(digest(path)==expected, f"Source changed: {path.name}")
        libs.append(json.loads(path.read_bytes())["cards"])

    def ref(library, index, point):
        card=libs[library][index]
        item=card["refs"][point]
        return {"source":["Cowen","投机实验室"][library], "topic":card["title"],
                "date":item["date"], "seconds":item["sec"],
                "note":item.get("note",item.get("point")),
                "url":f"https://www.youtube.com/watch?v={item['id']}&t={item['sec']}s"}

    result=[]
    notes=iter(NOTES)
    for group in P["families"]:
        for factor,params,levels in group["specs"]:
            name,formula,inputs,role,idea,limits,crl,sl=next(notes)
            result.append(dict(id=factor,version=P["version"],group=group["name"],name=name,
                               formula=formula, inputs=inputs,role=role,params=params,
                               probes=levels,idea=idea,limits=limits,refs=[ref(0,*crl),ref(1,*sl)]))
    check(len(result)==len(NOTES), "Incorrect mapping")
    gaps=[dict(group=g,name=n,reason=reason,ref=ref(lib,i,j)) for g,n,reason,lib,i,j in GAPS]
    return dict(id=P["id"],factors=result,gaps=gaps)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("cowen",type=Path)
    parser.add_argument("lab",type=Path)
    args=parser.parse_args()
    mapping=make_map(args.cowen,args.lab)
    (HERE/"catalog.json").write_text(json.dumps(mapping,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
