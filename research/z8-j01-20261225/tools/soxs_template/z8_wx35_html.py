"""WX35 final rendering pass on unchanged sealed measurements and reports."""
import json
from .z8_wx35_report import *
def run():
    if not (C/'state.json').exists():
        from . import z8_wx35_report as author
        from types import FunctionType
        build=FunctionType(author.run.__code__,dict(vars(author),json=json))
        build()
    seals=read_json(C/'state.json')['evidence']
    for k,v in seals.items():assert verified(R/k)==v
    doc=template.replace('GUIDE',html(guide)).replace('NOTES',html(notes)).replace('PACK',json.dumps(dict(m=data(A,'roles'),s=data(B,'scores'),c=data(B,'choices'),tr=data(X,'summary'),plan=data(X,'plan'),cards=data(C,'cards')),ensure_ascii=False,separators=(',',':')))
    dest0=cat(C);atomic_write(dest0/'WX35.html',doc.encode())
    atomic_write(dest0/'WX35.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(dest0/'WX35.html'),report=digest(C/'report.md'),standard=digest(C/'standard.md'),state=digest(C/'state.json'))))
    print(dest0,len(doc))
if __name__=='__main__':run()
