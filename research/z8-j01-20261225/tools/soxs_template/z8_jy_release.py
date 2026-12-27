"""Render the sealed JY comparison with the JSON serializer supplied explicitly."""
from . import z8_jy_report as report
import json
def run():
    v=report.V
    seals={s.name:report.verified(s)for s in report.bundles+[v]}
    text=(v/'report.md').read_text('utf8').split('\n\n## 策略编号')[0]
    obj=dict(labels=report.labels,pair=report.pairs0,ds=report.np.load(report.study/'clock.npz')['dates'].tolist(),span={ph:[l,h]for ph,l,h in report.spans},metrics=report.data(v,'comparison'),split=report.data(report.Q,'split'),effects=report.data(report.U,'effects'),nav={c+k:report.loadp(c,k)['nav'].tolist()for c,k in report.product(report.cost,report.sets)})
    doc=report.HTML.replace('OPTIONS',''.join('<option value="'+k+'"'+(' selected'if k=='JY02'else '')+'>'+report.labels[k]+'</option>'for k in report.pairs0)).replace('NOTES',report.render(text)).replace('DATA',json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    root=report.cat(v)
    report.atomic_write(root/'JY01-05.html',doc.encode())
    report.atomic_write(root/'JY01-05.binding.json',report.canonical(dict(seals=seals,html=report.digest(root/'JY01-05.html'),state=report.digest(v/'state.json'),report=report.digest(v/'report.md'),code=report.digest(report.Path(__file__)))))
    print(root,len(doc))
if __name__=='__main__':
    if not (report.V/'results.json').exists():
        report.d.locally(report.run,json=json)()
    run()
