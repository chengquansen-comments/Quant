"""Aggregate-only offline shadow and insurance report. Never read or publish private logs."""
from .z3_shadow84 import verify,study,real,read_json,atomic_write,canonical,Path,q,json
def run():
    rec=verify()
    evidence={}
    for root in (study.RUN,real.RUN):
        evidence[root.name]=study.z.pool.shared.old.verified(root)
    result=read_json(study.RUN/'results.json')['results']
    trials=read_json(study.RUN/'protocol.json')
    cal=read_json(real.RUN/'results.json')['results']
    history=read_json(study.v.OUT/'ledger.json')
    dates=history['dates']
    windows={}
    for cost in ('main','stress'):
        t=history['paths']
        y,b=[study.np.array(t[k][cost]['nav']) for k in (study.SHADOW,study.LABEL)]
        episodes=trials['parameters']['support'][cost]['0.05']
        v=result[study.SHADOW]['historical'][cost]['0.05']
        windows[cost]=[]
        for idx,episode in enumerate(episodes):
            sub=[g for i,g in enumerate(episodes) if idx!=i]
            after=study.diagnostic(y,b,sub)
            windows[cost].append([dates[episode[0]],dates[episode[-1]],len(episode),v['log_diff'][idx],after['improvement']])
        print(cost,windows[cost])
    meta=dict(version=rec['strategy'],insurance=result[study.SHADOW]['historical'],rule=study.RULE,calibration=cal,episodes=windows)
    out=study.ROOT.parent/'backtest_catalog'/'z3-shadow84_20261220.html'
    atomic_write(out,PAGE.replace('METAHERE',json.dumps(meta,allow_nan=False)).encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(code=q.digest(Path(__file__)),html=q.digest(out),sources=evidence,status=rec['status'])))
PAGE="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Z3.84 正式影子候选</title>
<style>body{font:16px/1.7 system-ui;color:#16354c;background:#f3f6f8;margin:26px auto;max-width:1050px;padding:0 14px}header,section{background:white;padding:15px 24px;border-radius:14px;margin:14px 0}header{background:#113651;color:white}h1{font-size:27px}h2{font-size:20px;color:#006859}select{font-size:16px;padding:9px}div{overflow:auto}table{border-collapse:collapse;white-space:nowrap;width:100%}th,td{padding:7px;text-align:right;border-bottom:1px solid #dae4ec}th{background:#e2f2ef}td:first-child{text-align:left}small{color:#43647a}</style>
<header>2026-12-20　/　正式组合 Z3.73-20　/　只读
<h1>Z3.84 正式影子候选</h1>原挂法和影子使用同一净数量。影子报价不发送给交易所。历史未通过项目保留，前瞻配对从登记后另起。</header>
<section><h2>日常检阅</h2>北京时间05:20核对仓位与双报价预览。08:00记录首挂盘口，纽约常规开盘核实余量和条件报价。次日到期后，分别核对实收、原版模拟和影子模拟。缺失盘口和未绑定订单都不填零。<p>单币加密目标降至零时向卖一靠近50%，下降未归零时靠近25%。加仓、目标未降的卖出及V7沿用原挂法。以当前双边盘口保护原参考价，再向被动方向取整。历史使用开盘成交价外侧一跳，真实卖一只用于后续观察。</p></section>
<select id="cost"><option value="main">主成本 · 10 基点</option><option value="stress">压力成本 · 30 基点</option></select><main id="panel"></main>
<section><h2>尚未通过完整验证</h2>2021-10-06 至 2026-12-18 为已见历史。收益集中度、相邻参数和独立前瞻仍需验证。保险诊断不追认历史，也不会自动修改正式版。数据只含历史汇总，不含账户或凭据。</section>
<script>
const data=METAHERE,pct=x=>x==null?'—':(100*x).toFixed(2)+'%',table=(head,rows)=>'<div><table><tr>'+head.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table></div>';
function show(){const c=document.getElementById('cost').value;
let s='<section><h2>Z3.91　整仓清仓后的危机保护</h2>事后按原挂法需清仓的任一币在08点至到期24小时跌幅分组。相距不超过21个共同决策的清仓合并，每个清仓取两期组合净收益并集。5%为主口径，3%和7%检验敏感性。';
s+=table('跌幅 改善组数 原尾损 影子尾损 尾损降幅 非危机拖累',Object.entries(data.insurance[c]).map(([k,v])=>[pct(+k),v.wins+'/'+v.events,pct(v.tail_ref),pct(v.tail),pct(v.improvement),pct(v.premium)]));
s+='<p>诊断目标为至少5组，覆盖率至少60%，危机期间最差20%区间的平均损失相对减少至少10%，非危机年化对数拖累至多0.5个百分点。负拖累为增益。</p>';
s+=table('首日 末个信号日 清仓日数 对数贡献 剔除该组后尾损降幅',data.episodes[c].map(r=>[...r.slice(0,3),pct(r[3]),pct(r[4])]));
s+='<small>逐组剔除只重新计算尾损样本，不改写成交路径。单独低频保险验证仅适用于整仓退出规则，不能豁免 Z3.84 整体标准。</small></section><section><h2>Z3.93　历史真实委托校准</h2>2026-12-07 至 12-19 的既有 Z2 被动订单。提交所在分钟开始的60分钟内，比较实际是否全成与相同限价、数量下的分钟模拟，模拟排除首尾分钟。不同原单和替换单分别评估。';
s+=table('分组 订单数 实收全成 首分钟全成 模拟全成 漏判 误判',Object.entries(data.calibration.groups).map(([key,u])=>[key,u[c].n,u[c].actual,u[c].first_minute,u[c].predicted,u[c].miss,u[c].false]));
document.getElementById('panel').innerHTML=s+'<p>模拟未复现实际盘口排队。比较提供成交模型误差证据，不能直接外推影子报价的实盘收益。</p></section>'}
document.getElementById('cost').onchange=show;show()
</script></html>"""
if __name__=='__main__':run()
