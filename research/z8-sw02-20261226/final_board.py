"""SW02 and SW03 combined, offline interactive dashboard, no third-party scripts."""
from pathlib import Path
import render as ui
import json, csv
from hashlib import sha256

def build(first,second,dest):
    runs=[]
    for n,folder in enumerate([first,second]):
        rec=json.loads((folder/'results.json').read_bytes())
        labels=dict(ui.KEYS)
        if n:
            items=list(labels.items())
            items[0]=('Z8.SW03-nursery@0.1.1','保留 195 版')
            items[3]=('Z8.SW03-cash@0.1.1','保留 195 版同预留现金')
            labels=dict(items)
        def read(file):
            path=folder/file
            assert sha256(path.read_bytes()).hexdigest()==rec['artifacts_sha256'][file]
            with path.open(encoding='utf-8-sig') as f:
                rows=csv.DictReader(f)
                return [x for x in rows if x['key']in labels and x['scenario']in ui.SCENARIOS]
        m=read('metrics.csv');g=read('recovery.csv')
        assert len(m)==100 and len(g)==400
        runs.append(dict(labels=labels,scenarios=ui.SCENARIOS,metrics=m,recovery=g))
    html=ui.HTML.replace('Z8.SW02-joint@0.1.0','SW02 @0.1.0　·　SW03 @0.1.1')
    html=html.replace('第三仓保留多少机会，双核心恢复时又能否及时收回额度？','按复利和每次核心恢复两项要求共同评估。切换方案可核对每一项取舍。')
    html=html.replace('<nav><div>','<nav><div><label>研究版本　<select id="variant"><option value="0">SW02 · 替换选标</option><option value="1" selected>SW03 · 保留 195</option></select></label>')
    html=html.replace('<div class="eyebrow">01　复利与风险　 /　 联合版</div>','<div class="eyebrow" id="method"></div>')
    html=html.replace('<p>水将原可贷上限','<p>SW03 修正版先排除 195 当月首选，再扣掉 195 所需的当日新增额度。保留 195 主仓，当核心许可名义增加时从闲置预留中优先归还。新增候选只动用剩余空间，试验上限为权益的 5%。SW03 在看到第一轮结果后才提出，使用同一段历史。</p><p>SW02 的水将原可贷上限')
    html=html.replace('const D=__DATA__, keys=Object.keys(D.labels), $=', 'const runs=__DATA__; let D=runs[1], keys=Object.keys(D.labels);const $=')
    html=html.replace('function refresh(){',"""$('variant').onchange=()=>{D=runs[+$('variant').value];keys=Object.keys(D.labels);refresh()};
function refresh(){
 $('method').textContent=keys[0]+(D===runs[1]?'　 /　 保留成熟主仓，剩余额度培育候选':'　 /　 收紧预留并替换选标');
""")
    html=html.replace('储备与培育的联合检验','第三仓的储备与培育').replace('联合版','研究版')
    html=html.replace('按研究账本的尾部损失口径列示','取最差 5% 共同期平均损失，Calmar 采用共同收盘回撤')
    html=html.replace("['天然气贡献',pct(a.gas)","['天然气贡献',num(10000*a.gas,2)+' 基点'")
    html=html.replace('__DATA__',json.dumps(runs,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(html.encode())
if __name__=='__main__':
    d=Path(__file__).resolve().parent
    build(d/'run02',d/'run03',d/'catalog/SW02-SW03.html')

