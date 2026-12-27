"""Bundle the two independent V7 opening studies and the SV01 account analysis."""
from pathlib import Path
import json, csv, tempfile, numpy as np
import view
def build(one,two,three,dest):
    def rows(root,file):return list(csv.DictReader((root/file).open(encoding='utf-8-sig')))
    items=[]
    for src,name,keys,ix,archive,columns in [
          (two,'SV02',['increment','all','half'],'index_open.csv','exact.npz','outer.csv'),
          (three,'SV03',['drift','up','down'],'drift_index.csv','drift.npz','drift.csv')]:
        stats=rows(src,columns)
        with np.load(src/archive)as z:
            dates=z['ds'][-len(z['n0']):].tolist();cut=dates.index('2021-10-06')
            for c in ['main','stress']:
                book={r['key']:z['n'+r['i']] for r in rows(src,ix) if r['cost']==c and r['case']=='normal'}
                base=next(k for k in book if k.startswith('soxs-'))
                for k in [base]+['Z8.'+name+'-'+s+'@0.1.0' for s in keys]:
                    for win,l,h in [('early',0,cut),('main',cut,len(dates)-1)]:
                        r=next(q for q in stats if q['cost']==c and q['case']=='normal' and q['key']==k and q['period']==win)
                        a=book[k][l:h+1];b=book[base][l:h+1]
                        v=(a/b)/(a[0]/b[0])-1
                        seq=list(range(0,len(v)-1,3))+[len(v)-1]
                        items.append(dict(name=name,key=k,cost=c,win=win,cagr=r['cagr'],dd=r['dd'],terminal=r['multiple'],
                           altered=int(r['altered'])if name=='SV02'else int(r['adds'])+int(r['cuts']),
                           rel=[round(v[j],8) for j in seq]))
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'one.html'
        view.build(one,p)
        src=p.read_text(encoding='utf8')
    section="""<section id="stand">
<div class="row"><div><div class="kicker">V7 独立仓　 /　 次开盘核验</div><h2>调整带来的累计财富差</h2></div>
<label>窗口<select id="window"><option value="main">2021-10-06 至 2026-12-10</option><option value="early">2019-09-03 至 2021-10-06</option></select></label></div>
<div class="row"><label>外层规则<select id="book"><option value="SV02">SV02 只限制原有增购</option><option value="SV03">SV03 趋势微调</option></select></label><span id="vkey"></span></div>
<svg viewBox="0 0 960 175" id="plot" role="img" aria-label="候选相对原 V7 终值的历史轨迹" style="width:100%;display:block;margin:14px auto"></svg>
<div id="openstats"></div>
<p class="note">折线为主候选净值相对于原 V7 的变化，每 3 期显示一个点并保留期末。仅此区采用原 V7 开盘账本，只跟随成本、窗口和外层规则切换。内层信号与原成交路径冻结，表内统计包含所有交易日。外层换档保留原 170% 开盘限额。不能将独立结果直接加到 J01。</p></section>"""
    js="""const openitems=__ITEMS__;
function refreshOpen(){
 const rows=openitems.filter(r=>r.name===$('book').value&&r.cost===state.cost&&r.win===$('window').value);
 const v=rows[1].rel,m=Math.max(.001,...v.map(x=>Math.abs(x)))*1.12;
 const line=v.map((x,i)=>(i?'L':'M')+(83+i*864/(v.length-1)).toFixed(1)+' '+(85-x*72/m).toFixed(1)).join(' ');
 $('vkey').textContent=rows[1].key+'　终值差 '+pct(v.at(-1));
 $('plot').innerHTML=[1,0,-1].map(t=>'<path d="M83 '+(85-72*t)+'h864" stroke="'+(t===0?'#76928c':'#dbe6e1')+'"/><text x="74" y="'+(90-72*t)+'" font-size="14" fill="#526969" text-anchor="end">'+pct(m*t)+'</text>').join('')+'<path d="'+line+'" stroke="#007666" fill="none" stroke-width="2.5" stroke-linejoin="round"/>';
 $('openstats').innerHTML='<div class="sheet"><table><thead><tr><th>独立策略</th><th>年化</th><th>回撤</th><th>倍数</th><th>终值差</th><th>改动开盘数</th></tr></thead><tbody>'+rows.map((r,i)=>'<tr class="'+(i===1?'picked':'')+'"><td>'+(i===0?'原 V7':r.key)+'</td><td>'+pct(r.cagr)+'</td><td>'+pct(r.dd)+'</td><td>'+fmt(r.terminal)+'</td><td>'+pct(r.rel.at(-1))+'</td><td>'+r.altered+'</td></tr>').join('')+'</tbody></table></div>';
}
$('window').onchange=refreshOpen;$('book').onchange=refreshOpen;
"""
    js=js.replace('__ITEMS__',json.dumps(items,separators=(',',':')))
    src=src.replace('<footer>',section+'<footer>').replace('function refresh(){',js+'function refresh(){\n refreshOpen();')
    src=src.replace('Z8.SV01-failure@0.1.0　 /　 只读研究','SV01 · SV02 · SV03　 /　 只读研究').replace('<main>','<main><p class="call">研究结论　保留原 V7。主窗减仓减少了部分尾损，也削弱了修复参与。下方最后一节可独立查看次开盘回放。</p>')
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(src.encode('utf-8'))
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    if (root/'run').exists():build(root/'run',root/'open',root/'drift',root/'catalog/SV01-SV03.html')
    else:
        r=root.parents[1]/'data/local/soxs_template/research'
        build(r/'z8-sv01-r2_20261227',r/'z8-sv02_20261227',r/'z8-sv03_20261227',r.with_name('backtest_catalog')/'z8-sv01-r2_20261227/SV01-SV03.html')

