"""Build a derived research ledger, Hub knowledge records and retired signal cards."""
import csv,json
from pathlib import Path

project="multi-scale-cycle-research"
repo="https://github.com/chengquansen-comments/Quant"
base=repo+"/blob/4967841966d7aa0e2376b103abbe9e877ca7532b/research_hub/projects/"+project+"/"
def put(file,content):
    p=Path(file)
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(content,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf8")

def load(file):
    return json.loads(Path(file).read_bytes())

def remember(key,claim,assets,window,refs,notes,counter,category):
    put(f"knowledge/{key}/v1.json",dict(protocol_version="1.0.0",project_id=project,knowledge_version="v1",
        knowledge_id=key,assets=assets,claim=claim,sources=[base+x for x in refs],category=category,
        evidence_grade="已见历史，自审",conditions=notes,counterexamples=counter,experiment_version="v1.0.0",
        data_window=window,dependency=[]))

remember("soxs-intraday","SOXX 收盘下跌不能完整覆盖真实 SOXS 盘中空头风险，主情景漏 162/532。",
    ["SOXS","SOXX"],"2016-10-13..2026-10-21",["r06/labels.json","design06.md","r08/self_review.json"],
    ["五日路径，5% 年化借券情景，回补 3.6bp，固定股数"],["即使换用 SOXS 自身收盘仍漏掉 150 个窗口"],"historical_description")
remember("nfci-vintage","四周变化首版拼接与同一发布日期的历史版本在 520 周中 86 周反号。",
    ["NFCI","BTC","SOXX"],"2016-10..2026-10",["r11/vintages.csv","r12/scores.csv"],
    ["首发日期次日起，依赖本地版本档案"],["共同版本仍未优于风险基线"],"historical_description")
remember("range-conditional","在已有价格状态上叠加五日振幅没有通过两只行业 ETF 的冻结门槛。",
    ["SOXX","SMH"],"2024-01-02..2026-10-14",["freeze04.md","r04/results.json","r04/self_review.json"],
    ["五日收盘路径触及负 5%"],["2025 年两项均正"],"falsified_hypothesis")
remember("downside-transfer","30 日下行波动单变量跨期优越性未通过，仍可作对手。",
    ["SOXX"],"2004-01-02..2016-10-05",["r09/attribution.csv","r10/results.json","freeze10.md"],
    ["历史时段反向迁移"],["2024—2026 单变量逐年优于 B"],"falsified_hypothesis")
remember("soxs-excursion","冲高回落因子未通过真实 SOXS 高点风险的冻结检验。",
    ["SOXS"],"2023-01-03..2026-10-14",["freeze08.md","r08/results.json","r08/self_review.json"],
    ["模型中的反向价格仅用于特征"],["2026 年局部改善，0% 和 10% 借券全窗仍负"],"falsified_hypothesis")

ledger=[]
for n in [1,2,3,5,7,12,14]:
    folder=f"r{n:02}"
    for row in csv.DictReader(open(folder+"/scores.csv",encoding="utf8")):
        ledger.append(dict(id=folder+"-"+row["id"],asset=row["asset"],stage="L1",skill=float(row["skill"]),
            n=int(row["n"]),outcome="EXPLORATORY" if row["pass_screen"]=="True" else "REJECTED",path=folder+"/scores.csv"))
assert len(ledger)==25
specs=[
 ("RANGE5-SOXX","SOXX","r04","五日振幅可能暴露收盘波动遗漏的风险。","B 加 sqrt(mean₅(log(H/L)²)/(4 log 2))","未来五个交易日最低收盘跌幅达到 5%","Alpaca split","last_range","X","holm","confirm.py"),
 ("RANGE5-SMH","SMH","r04","五日振幅可能暴露收盘波动遗漏的风险。","B 加 sqrt(mean₅(log(H/L)²)/(4 log 2))","未来五个交易日最低收盘跌幅达到 5%","Alpaca split","last_range","X","holm","confirm.py"),
 ("SOXS-EXCURSION","SOXS","r08","盘中冲高回落反映仅看收盘可能漏掉的空头风险。","B 加 mean₂₁(log(H/C))，B 特征基于价格倒数","未来五交易日真实 SOXS 盘中固定股数空头损失达到初始名义 15%，借券 5% 情景，回补费 3.6bp","Alpaca split","last_reading","X","bonferroni","validate_short.py"),
 ("SOXX-DOWN30","SOXX","r10","仅保留下行波动或可减轻多变量估计噪声。","只用 sqrt(mean₃₀(min(log(C/C前),0)²))","未来五个交易日最低收盘跌幅达到 5%","Yahoo 历史拆股收盘，复权敏感性","last_reading","Down","bonferroni","transfer.py")]
for key,asset,r,idea,formula,target,feed,reading,model,pval,script in specs:
    a=load(r+"/results.json")
    a=a[asset] if r=="r04" else a
    assert a["status"]=="REJECTED"
    ledger.append(dict(id=key,asset=asset,stage="L2",skill=a["skill"],n=a["n"],outcome=a["status"],path=r+"/results.json"))
    stamp=("最后一条输入于 "+a["last_receipt_utc"]+" UTC 入库。") if "last_receipt_utc" in a else "逐日实际可用时间未核实，仅有回补历史。"
    title=f"""# {key} @1.0 · {asset} 风险信号研究卡

**REJECTED · UNKNOWN**　仅归档，禁止用于配置或交易。已见历史，自审。

{idea}模型使用 {formula}。目标为{target}。每日完整收盘后才可计算，数据取自 {feed}。{stamp}测试档截至 {a['last_input']}，该档最后原始因子值 {a[reading]:.6f}，不是当前风险概率或实时状态。

{a['first']} 至 {a['last']}，{a['n']} 个原点，{a['events']} 个事件原点，{a['separated']} 个不重叠标签。Brier 由 B 的 {a['B']:.6f} 变为 {a[model]:.6f}，相对改善 {a['skill']:+.3%}。单侧调整后 p 为 {a[pval]:.4f}。配对损失差未调整 95% 区间 [{a['ci'][0]:.6f}, {a['ci'][1]:.6f}]。

失效条款见[预先冻结的标准](../freeze{r[1:]}.md)，未通过项为 {', '.join(a['failed'])}。该版本已关闭。历史价格回补、口径变更或延迟均不能解释为及时可用。只用于设计对照与反证。

[计算](../{script}) · [复现](../README.md) · [完整输出](../{r}/results.json) · [独立代码自审](../{r}/self_review.json)
"""
    Path("cards").mkdir(exist_ok=True)
    Path("cards",key+".md").write_text(title,encoding="utf8")
from update import extend
put("ledger.json",extend(ledger))
put("application.json",dict(production=False,orders=False,confirmed=[],application_candidates=[],watch=[],
    archived=[dict(id=k,version="1.0",asset=s,status="REJECTED",reading="UNKNOWN",card=f"cards/{k}.md") for k,s,*_ in specs],
    l3="未启动。须有新增可信预测增量，按同一账户路径核验净收益、回撤、波动调整后收益、尾损、误漏报、提前量、反弹机会与换手成本。"))

from cards30 import deliver
put("application.json",deliver(load("application.json")))

from cards33 import deliver as deliver33
put("application.json",deliver33(load("application.json")))

from notice57 import attach
attach()

app=load("application.json")
app["historical_updates"]=[dict(id="PRE-UPDATE-SOXS",asset="SOXS",version="1.0",
    status="HISTORICAL_UPDATE_ONLY",reading="UNKNOWN",card="cards/PRE-UPDATE-SOXS.md")]
put("application.json",app)
app["historical_updates"].append(dict(id="ORIGINAL-PRE-SOXS",asset="SOXS",version="1.0",
    status="HISTORICAL_UPDATE_ONLY",reading="UNKNOWN",card="cards/ORIGINAL-PRE-SOXS.md"))
put("application.json",app)

from cards267 import register
register()

from cards295 import register as meetings
meetings()

app=load("application.json")
app["historical_limited"].append(dict(id="ANNOUNCEMENT-SHARE-RATIOUSDT",asset="RATIOUSDT",version="1.0",
    status="HISTORICAL_LIMITED",reading="UNKNOWN",card="cards/ANNOUNCEMENT-SHARE-RATIOUSDT.md"))
put("application.json",app)

# R457 is a rolling-label estimate only. Keep the original limitations on replay.
assert load("r457/results.json")["g-2-S"]["status"]=="HISTORICAL_LIMITED"
assert load("r458/preview.json")["official_reading"]=="UNKNOWN"
app["historical_limited"].append(dict(id="US-ROLL-CARRY-g-2-S",asset="US_REAL_GDP",version="1.0",
    status="HISTORICAL_LIMITED",reading="UNKNOWN",card="cards/US-ROLL-CARRY-g-2-S.md",
    sensitivity="FAMILY_AND_PHASE_SENSITIVE",sensitivity_ref="r580/tests.csv",
    transfer="NO_INVESTMENT_APPLICATION",interpretation="ROLLING_LABEL_ONLY",negative_control="r610/summary.csv"))
put("application.json",app)
