import model as main
import cap_r2 as cap
import sys
import measure13 as m
from pathlib import Path
sys.path.insert(0,str(main.H.with_name('z8-sw02-20261226')))
import robust
from baseline import save,load,digest,hashes,freeze,write_frozen
H=main.H
def finish(d,stats):
    proto=load(d/'protocol.json')
    files={x.name:digest(x)for x in d.iterdir() if x.is_file() and x.suffix in ('.npz','.json','.csv') and x.name not in ('results.json','protocol.json','failed_run.json')}
    write_frozen(d/'results.json',dict(strategy_id=proto['strategy_id'],strategy_version='0.1.0',
       protocol_sha256=digest(d/'protocol.json'),artifacts_sha256=files,results=stats))
    print(d.name,hashes(d))
def seal(lib):
    d=lib.single
    freeze(d,lib.protocol())
    tab,data,ds=m.single(d)
    tab.update(robust.analyze(ds,data,list(dict.fromkeys(lib.family)),lib.near,lib.events))
    tab['archive_ranking']=tab.pop('rb_folds')
    for name,items in tab.items():save(d,name,items)
    finish(d,dict(paths=len(load(d/'index.json')),primary=lib.K,orders=False,forward=0,promotion=False,
       scripts={q.name:digest(q)for q in [H/'measure13.py',Path(__file__),Path(robust.__file__)]}))
if __name__=='__main__':seal(main if sys.argv[1]=='single'else cap)

