from pathlib import Path
import sys, json
import five_r2 as initial,focus
from baseline import freeze, save, H as olddir, digest,write_frozen,hashes
import measure_sv as m
sys.path.insert(0,str(olddir.with_name('z8-sw02-20261226')))
import robust
HOME=Path(__file__).resolve().parent
def finish(folder,stats):
    p=m.read(folder/'protocol.json')
    hashes0={item.name:digest(item)for item in folder.iterdir() if item.is_file() and item.suffix in ('.csv','.npz','.json')and item.name not in ('protocol.json','results.json','failed_run.json')}
    write_frozen(folder/'results.json',dict(strategy_id=p['strategy_id'],strategy_version=p['strategy_version'],
        protocol_sha256=digest(folder/'protocol.json'),artifacts_sha256=hashes0,results=stats))
    print(folder.name,hashes(folder),flush=True)
def seal(lib):
    folder=lib.single
    freeze(folder,lib.protocol())
    tbl,data,dates=m.single(folder)
    tbl.update(robust.analyze(dates,data,lib.keys,lib.near,lib.events))
    for name,rr in tbl.items():save(folder,name,rr)
    finish(folder,dict(paths=len(m.read(folder/'index.json')),primary=lib.K,independent_forward=0,promotion=False,
        code={p.name:digest(p) for p in (Path(__file__),Path(m.__file__),Path(robust.__file__))}))
if __name__=='__main__':seal(initial if sys.argv[1]=='single'else focus)

