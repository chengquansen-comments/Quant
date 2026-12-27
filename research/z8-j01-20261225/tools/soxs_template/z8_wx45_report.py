"""WX45–46. Chinese decision report, evidence binding and offline path comparisons."""
from .z8_wx45_boost import *
from .z8_wx38_report import render,sel
from tools.data_center.storage import atomic_write,canonical
bundles=[A45,B46,C46,L46,D46,H46]
labels45=dict(J='正式 J01',metal='固定风险额度',earth='回撤收紧额度',new='只限新增',single='只限单仓',pool='只限合计',v7='只调整 V7',crypto='只调整加密',low='收紧版 ×0.8',high='收紧版 ×1.2',short='水位 21 期',long='水位 126 期',slower='首步 2.5 点',faster='首步 7.5 点',boost='仅撤增强',buffer='回撤收紧仅撤增强')
note45="""# WX45 与 WX46　尾部损失、回撤和趋势收益

保留正式 J01。固定风险额度能削减最严重的单日损失和深度回撤次数，但损失了太多趋势收益。动态收紧比固定额度更伤复利。本轮没有通过验收的方案。

## 同一账本的主要结果

TABLE

2021-10-06 至 2026-12-10，1,300 个纽约共同收益期，固定执行规模 75,000 U，按期复合的三仓收益指数。以 2025-09-05 共同收盘为分界，之前 982 期无 HYPE，之后 318 期含 HYPE。仓位、历史高水位状态和资金延续，表中各段风险统计从段首重新计高水位。两段行情不同，不能据此推断 HYPE 的因果作用。

主表为主成本。最大回撤和次数按日历净值，每次回到前高才结束一个回撤事件。最差一期按相邻共同收盘，可能跨周末。主成本最差日历日也发生在 2025-10-10，J01、固定风险额度、回撤收紧额度分别为 −16.71%、−11.86%、−11.86%。上涨捕获是 J01 上涨期候选收益之和除以同期 J01 收益之和。终值差是期末指数之比减一。高复利下，年化差会进一步累积到终值。

## WX45　土的风险承载

先问同一意外冲击落在现有目标上会损失多少。加密所有币同时下跌 15%。V7 把 SOXS 和 SOXL 穿透为相反的三倍行业方向，先合并再承受行业不利 5%，SPY 另按 5%。第三仓用预留额度的 5% 计入压力。该设定是情景，不能覆盖所有成交、跳空和跟踪偏差。未退出库存与换仓新仓先成压力另列。

固定额度用账户权益的 10% 限制每个核心的情景损失，双核心合计加第三仓压力不超过 15% 为目标。先处理单仓，再按比例收紧合计，避免重复相乘。动态版以本策略过去 63 期含当前的已结算最高权益为参照，回撤从零扩大到 20% 时将两个额度线性减至一半，再深也保留一半额度。回撤抹平后额度回升。只用截至决策当时的账本。

主成本 J01 原目标的合计情景损失超过 15% 的前后两段分别有 240、79 天，连续超限段 51、15 个。单看加密超过 10% 的天数为 198、38 天，后段仅两段连续超限。四次真实模拟单期亏损超过 10% 分属两种情况，早期主要由加密贡献，后期以 V7 为主。样本不足以据此反推最优冲击幅度。

## WX46　金的操作权限

超预算的新增风险先限制，原有风险首次额外减仓最多为原目标的 5 个百分点，连续超限后每期最多 10 点。压力缓和连续两次才逐步恢复，每期最多 10 点。只恢复至当期允许的目标，原目标清零照常执行。只限新增版直接按已有风险和新增缺口约束，原有风险不主动削减。按核心同比控制，不能保证每条腿都不发生换仓。第三仓沿用原规则，不重复分配释放的额度。

固定版在 2025-10-10 将损失从 16.71% 减至 11.86%，但仍超过 10%。主成本 15% 以上回撤由 11 次降至 4 次，水下超过 15% 的时间由 147 天减至 36 天。回撤收紧版同为 4 次，水下达到 52 天。压力成本下，J01、固定版、收紧版的最大回撤为 23.27%、22.67%、22.98%，15% 回撤次数为 13、4、5 次。额度最紧的邻域把主成本最差一期减至 9.96%，压力仍亏 10.03%，主成本上涨捕获仅 64.72%。

## 分段与等敞口对照

ERA

上表各段按主／压并列。对应段恒定对照按加密、V7 两个核心的实际平均名义分别配平，入篮日可以重设一次。全窗另有整段恒定的独立对照。两者都从开账重跑，库存和费用连续，允许误差每仓及合计均为 0.10 个百分点。系数利用已知均值，只供归因。

主成本固定版和对应全窗恒定对照的平均总名义为 65.42% 和 65.46%。固定版将最差一期从对照的 −14.84% 改善到 −11.86%，15% 回撤由 6 次降至 4 次，最大回撤反而由 19.27% 扩大到 21.23%，终值落后 49.10%。回撤收紧版相对自身对照的终值落后 62.91%。九组主要干预在两成本、两个时期都输给各自分段配平对照。

## 为什么保护和复利背离

主成本 J01 收益超过 10% 的有 38 期，亏损超过 10% 的只有 4 期。固定版把后者降至 1 期，也把前者降至 9 期。按 J01 涨跌日分解，固定版在下跌期多 184.09 个累计净对数百分点，上涨期少 359.34 个，其中从前高以下起步的上涨期少 248.66 个。对数差可加，不能直接当作终值差。

例如 2024-03-05，J01 跌 11.45%，固定版只跌 5.99%。下一共同收盘 J01 涨 19.06%，固定版涨 9.36%。两期复合 J01 为 +5.42%，固定版 +2.82%。只看第一天会高估保护价值。

追加反证只允许撤回本次回放实际生效的增强倍率，保留基础目标。原有增强首步最多 2.5 点，连续后每次 5 点，恢复确认两期后每次 5 点。若原倍率消失则不再压低基础仓。固定额度仅撤增强版主压上涨捕获 97.27%／97.22%，终值仍少 20.91%／21.87%，相对全窗等敞口少 9.70%／9.96%。压力成本最大回撤反而比 J01 高。该实验在看过首批结果后冻结，不能充当独立验证。

## 稳健性及执行边界

初始 14 条含 J01 的正常路径按双成本较低 Calmar 检查，六块 PBO 为 5%，八块为 0%，加入两条仅撤增强路径后相同。原八块 70 个切分中 67 次训练赢家为 J01。低 PBO 主要反映强基线稳定领先。经自相关修正 DSR 衡量各自夏普，不能证明相对组合改进。固定版 126 与 252 期首端非重叠 Calmar 胜率均为 20%，两成本同样不足。回撤收紧版六个邻域没有一个满足联合条件。前 504 期后每 126 期按此前已完成数据复选，七轮全部选 J01。后段只有 2 个完整 126 期和 1 个完整 252 期。逐年和撤去贡献块为同步差归因，未按事件改动原策略。独立前瞻为零。

固定版延迟一日、半量、旧仓阻塞时最差一期分别为 −13.48%、−12.20%、−12.51%。新仓先成的名义压力峰值从原 J01 的 96.98% 降至 79.26%，该数是压力代理，不能换算为真实强平概率。即使固定版的目标预算为 15%，分步退出下实际目标压力仍有 28 期超过 15%，按旧仓未退且新仓先成的工具名义压力上界为 200 期。新仓先成上界不代表实际损失。日线按纽约共同收盘和已完成 UTC20 信号，08 时原加密报价，分钟仅用于回放。主压单边 10／30 基点，保留资金费与参与率限制。V7 是各期目标和日损益比例代理，第三仓为开盘代理，未逐笔验证真实成交。

## 若只保护极端亏损，能承担多少成本

追加数学反证假定每个共同收益期末都精确补足组合超过 10% 的亏损，其他损益不变，并在每期扣同一比例费用。使末值恰好等于原 J01 的主成本费用约为每期 0.984 个基点。剔除最大赔付日的赔付后只剩 0.384 个基点。无 HYPE 和有 HYPE 两段相差很大，为 0.370 与 2.885 个基点。该上限依赖极少数事件，既无真实保单价格，也未覆盖基差、到期和流动性，只是事后成本尺度。没有据此模拟可交易收益。

研究建议保留 J01。若继续，先取得能覆盖主要风险腿的同期、可成交的保护性工具报价，以真实权利金、展期、基差和极端期间的成交记录检验非线性保护。没有这类证据前，不继续用同一批大跌反调风险上限。"""
shell="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>WX45–46 · 风险承载与趋势代价</title><style>body{background:#f5f4ef;color:#173343;font:16px/1.75 system-ui;max-width:1080px;margin:auto;padding:18px}header,article{border-radius:16px;background:white;padding:3%;margin-bottom:16px}header{background:#143745;color:white}h1{font-size:clamp(22px,4vw,37px);margin:10px 0}h3{color:#00685d}section{overflow:auto}table{border-collapse:collapse;width:100%;text-align:right;white-space:nowrap;font-size:14px}td{padding:7px;border-bottom:1px solid #d0ded9}td:first-child{text-align:left}tr:first-child{background:#e8f4ef;font-weight:650}select{padding:9px;margin:3px;border-radius:6px;border:1px solid #8ba9a3}svg{width:100%}summary{cursor:pointer}small{color:#496367}b{color:#007367}i{color:#b34e27;font-style:normal}</style><header>WX45　土　／　WX46　金　　·　　J01 历史研究<h1>少亏的那一天，值多少趋势收益？</h1>双成本 · 固定执行规模 75,000 U · 三仓连续 · 无委托</header><article>
<select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select>
<select id=p><option value=all>全历史</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select><select id=k>SELECT</select>
<h3>同窗回撤曲线</h3>深蓝为正式 J01　<b>绿色为干预</b>　<i>橙色为等敞口对照</i><div id=chart></div><small>图按共同收盘计算，表中最大回撤按日历净值。整段使用全窗配平，分段改用当段配平。</small><section id=main></section>
<h3>最差共同收益期</h3><section id=tail></section><small>按 J01 当段亏损排序。折扣是对该期原目标的额外缩减，实际成交另受余量约束。</small>
<h3>15% 以上回撤次数与上涨捕获</h3><section id=more></section><details><summary>执行压力 · 有回放的场景</summary><section id=stress></section></details></article><article>NOTE</article><script>
const d=DATA,$=k=>document.getElementById(k),pct=x=>(100*x).toFixed(2)+'%',tbl=(k,r)=>$(k).innerHTML='<table>'+r.map(a=>'<tr>'+a.map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){const c=$('c').value,p=$('p').value,k=$('k').value,f=p==='all'?'flat':'era',[l,h]=d.span[p],rows=d.stats.filter(v=>v.cost===c&&v.phase===p),get=(key,s)=>rows.find(x=>x.key===key&&x.case===s),a=get('J','normal'),b=get(k,'normal'),e=get(k,f),series=[d.nav[c+'Jnormal'],d.nav[c+k+'normal'],d.nav[c+k+f]],dd=series.map(z=>{let hi=z[l];return z.slice(l,h+1).map(x=>{hi=Math.max(hi,x);return 1-x/hi})}),m=Math.max(...dd.flat()),y=x=>20+150*x/m;
$('chart').innerHTML='<svg viewBox="0 0 940 213"><path stroke="#aaa" d="M80 20H930M80 170H930"/>'+dd.map((v,i)=>'<polyline fill="none" stroke-width="1.7" stroke="'+['#183c64','#007367','#b34e27'][i]+'" points="'+v.map((x,j)=>[80+850*j/(h-l),y(x)].join(',')).join(' ')+'"/>').join('')+'<text x="8" y="25">0%</text><text x="0" y="171">−'+pct(m)+'</text><text x="80" y="202">'+d.ds[l]+'</text><text x="818" y="202">'+d.ds[h]+'</text></svg>';
let cols=['版本','年化','相对终值','平均名义','最差一期','最大回撤','≥15% 次数','深回撤天数','上涨捕获'],line=(x,n)=>[n||d.names[x.key],pct(x.cagr),pct(x.relative),pct(x.gross),pct(x.worst),pct(x.dd),x.n15,x.time15,pct(x.capture)];
tbl('main',[cols,line(a),line(b),line(e,'等敞口对照')]);tbl('more',[cols,...rows.filter(x=>x.case==='normal').map(x=>line(x))]);
let val=(z,i)=>z[i+1]/z[i]-1,t=Array.from({length:h-l},(_,i)=>i+l).sort((i,j)=>val(series[0],i)-val(series[0],j)).slice(0,8);
tbl('tail',[['收盘','J01','干预','等敞口','加密折扣','V7 折扣'],...t.map(i=>[d.ds[i+1],...series.map(a=>pct(val(a,i))),...d.cuts[c+k][i].map(pct)])]);
tbl('stress',[cols,...rows.filter(x=>x.key===k&&['normal','delay','half','stuck'].includes(x.case)).map(x=>line(x,({normal:'正常',delay:'延迟一期',half:'半量',stuck:'换仓阻塞'})[x.case]))])}
for(let key of ['c','p','k'])$(key).onchange=draw;draw()</script></html>"""
def run():
    seals={a.name:verified(a)for a in bundles}
    E46.mkdir(exist_ok=True);p=read_json(D46/'protocol.json')
    p.update(strategy_id='Z8.WX45-46-review',data_visibility=dict(parents=seals.copy(),script=digest(Path(__file__))))
    p['variants']={k:v for a in bundles for k,v in read_json(a/'protocol.json')['variants'].items()};freeze(E46,p)
    tab=[r for f in [B46,C46,L46,H46]for r in data(f,'metrics')]
    keys=centres+variants46;dates=np.load(base22/'main.npz')['dates'].tolist();nav={};cuts={}
    def get(c,k,s='normal',ph='all'):return sel(tab,cost=c,key=k,case=s,phase=ph)[0]
    def path(c,k,s):
        if k in variants46:return H46/f'{c}-{s}-{k}.npz'
        return path46(c,k)if s=='normal'else (C46 if s=='flat'else L46)/f'{c}-{k}.npz'
    compare=[]
    for c in cost:
        for k in ['J']+keys:
            for s in (['normal']if k=='J'else ['normal','flat','era']):
                x=np.load(path(c,k,s));v=x['nav']/size;nav[c+k+s]=v.tolist()
                if s=='normal':cuts[c+k]=x['trace45'][:,6:8].round(8).tolist()
                for ph,l,h in spans:
                    r=get(c,k,s,ph)
                    assert abs(v[h]/v[l]/float(r['multiple'])-1)<1.e-9
                    if s=='normal'or(s=='flat')!=(ph=='all'):continue
                    t=get(c,k,'normal',ph)
                    dev=[float(t[q])-float(r[q])for q in ['cr','v','gross']]
                    assert max(abs(q)for q in dev)<=.001
                    compare.append(dict(cost=c,key=k,phase=ph,control=s,errC=dev[0],errV=dev[1],errSum=dev[2],vsFixed=float(t['multiple'])/float(r['multiple'])-1,ddDiff=float(t['dd'])-float(r['dd']),n15Diff=int(t['n15'])-int(r['n15'])))
    assert all(t['vsFixed']<0 for t in compare)
    table='|主成本版本|年化|最差一期|日历最大回撤|15% 次数|上涨捕获|相对 J01 终值|\n|---|---:|---:|---:|---:|---:|---:|\n'
    for k in ['J','metal','earth','new','single','pool','v7','crypto','low','boost','buffer']:
        for s in (['normal','flat']if k in ['metal','earth','boost']else ['normal']):
            a=get('main',k,s)
            table+='|'+labels45[k]+('的等敞口对照'if s=='flat'else '')+'|'+'|'.join(a[t]if t=='n15'else format(float(a[t]),'.2%')for t in ['cagr','worst','dd','n15','capture','relative'])+'|\n'
    era='|阶段|版本|最差一期|最大回撤|15% 次数|相对 J01 终值|相对分段等敞口终值|\n|---|---|---:|---:|---:|---:|---:|\n'
    for ph in ['pre','post']:
        for k in ['J','metal','earth','new','boost']:
            a=[get(c,k,'normal',ph)for c in cost]
            parts=['／'.join(r[t]if t=='n15'else format(float(r[t]),'.2%')for r in a)for t in ['worst','dd','n15','relative']]
            parts.append('—'if k=='J'else '／'.join(format(sel(compare,cost=c,key=k,phase=ph)[0]['vsFixed'],'.2%')for c in cost))
            era+='|'+('无'if ph=='pre'else '有')+' HYPE|'+labels45[k]+'|'+'|'.join(parts)+'|\n'
    msg=note45.replace('TABLE',table.rstrip()).replace('ERA',era.rstrip())
    rowsave(E46,'comparison.csv',[{q:r[q]for q in data(B46,'metrics')[0]}for r in tab])
    rowsave(E46,'paired.csv',compare)
    finish(E46,dict(forward=0,orders=False,qualified=[]));seals[E46.name]=verified(E46)
    report=msg+'\n\n## 版本与复现\n\n基准 '+j1+'。\n\n'
    for a in bundles:
        t=read_json(a/'protocol.json');report+=t['strategy_id']+'@'+t['strategy_version']+'　'+'、'.join((k+' = '+v)if isinstance(v,str)and v.startswith('Z8.')else k for k,v in t['variants'].items())+'\n\n'
    state=dict(baseline=j1,goal='无预测地约束单日冲击、回撤和趋势代价',completed=list(seals),evidence=seals,forward=0,orders_enabled=False,qualified=[],
      verified='风险集中上限对最差期与深回撤次数有效，代价是大涨和恢复阶段参与度损失。',negative='九组主要干预两段双成本均落后各自配平对照，滚动七轮保留原版。',limits='共同收盘非日内止损，V7及第三仓代理，极端事件稀疏，未验证非线性保护可交易性。',next='按真实可执行成本和基差核验非线性尾部保护可行性。')
    atomic_write(E46/'report.md',report.encode());atomic_write(E46/'state.json',canonical(state))
    payload=dict(names=labels45,nav=nav,cuts=cuts,ds=dates,span={q:[l,h]for q,l,h in spans},stats=tab)
    doc=shell.replace('SELECT',''.join('<option value="'+k+'">'+labels45[k]+'</option>'for k in keys)).replace('NOTE',render(msg)).replace('DATA',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    root=cat(E46);atomic_write(root/'WX45-46.html',doc.encode());atomic_write(root/'WX45-46.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(root/'WX45-46.html'),report=digest(E46/'report.md'),state=digest(E46/'state.json'))))
    print(root,len(doc))
if __name__=='__main__':run()
