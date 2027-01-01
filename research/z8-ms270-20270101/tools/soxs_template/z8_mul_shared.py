"""Daily-only Z8 adapter. Load only the established pure audit definitions, never the tick replay import tree."""
import os,sys,time,hashlib,json,csv,ast,io,math,traceback
from pathlib import Path
from types import SimpleNamespace
from datetime import date
from itertools import combinations
from statistics import NormalDist
from math import sqrt,e,isfinite,fsum
import numpy as np
from . import z8_hype_floor as hype
src=Path(__file__).resolve().parent
root=src.parents[1]
R=root/'data/local/soxs_template/research'
home=R/'z8-ms253-256-transmission_20270101';cat=R.parent/'backtest_catalog'/home.name
prev=R/'z8-ms249-252-transfer_20270101'
coverage=home/'00-input';plan=home/'00d-plan';data=home/'00e-daily'
stages=[home/q for q in ('01-source','02-link','03-recall','04-lean')]
locked=home/'05-lock';review=home/'06-screen';robust=home/'07-checks';final=home/'08-verdict'
COSTS=('main','stress');B='185EM';Z='246S';L='252L';G='251B'
anchors=[B,Z,L,G];order=[G,L,Z]
groups=[['253P'],['254C'],['255J','255R'],['256L']]
variants=sum(groups,[]);subjects=anchors+variants
N=1409;cut=109;dev=922;admit=1091;S=75000
def read_json(p):return json.loads(Path(p).read_bytes())
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def readrows(f):
    with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def defs(path,fn,**more):
    # All definitions originate in the read-only Quant workspace. Avoid importing historical market collectors.
    tree=ast.parse(path.read_text(encoding='utf-8-sig'))
    tree.body=[x for x in tree.body if isinstance(x,ast.FunctionDef)and x.name in fn]
    assert set(f.name for f in tree.body)==set(fn)
    ctx=dict(globals(),**more)
    exec(compile(tree,str(path),'exec'),ctx)
    return SimpleNamespace(**{k:ctx[k]for k in fn})
storage=defs(root/'tools/data_center/storage.py',['atomic_write','canonical'])
atomic_write=storage.atomic_write
writer=defs(root/'tools/market/jm8_v11.py',['write_frozen'],canonical=storage.canonical)
arch=defs(src/'z6_k84_r3.py',['freeze','finish','verify'])
engine=defs(src/'z1_audit_engine.py',['nav_stats'])
zstats=defs(src/'z1_audit_statistics.py',['batch_calmar','pbo'])
risk=defs(src/'z2_robustness.py',['windows','concentration','dsr','gate','verdict'],LIMITS={'win':.6,'windows':4},PASS='通过',FAIL='未通过',UNKNOWN='证据不足')
dailydd=defs(src/'z8_mx_audit.py',['dd']).dd
def outcsv(folder,tag,rows):
    assert rows,tag
    f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    atomic_write(folder/(tag+'.csv'),f.getvalue().encode('utf-8-sig'))
def writez(folder,tag,**items):
    f=io.BytesIO();np.savez(f,**items);atomic_write(folder/(tag+'.npz'),f.getvalue())
def loadz(f):
    with np.load(f,allow_pickle=False)as fs:return {n:fs[n]for n in fs.files}
def select(rows,**kwargs):return [r for r in rows if all(str(r[n])==str(v)for n,v in kwargs.items())]
def one(rows,**kwargs):
    r=select(rows,**kwargs);assert len(r)==1,(kwargs,len(r));return r[0]
baseproto=read_json(coverage/'protocol.json')
windows=baseproto['windows']
events=baseproto['parameters']['events']
phase={'actual':(cut,N),'dual':(cut,admit),'post':(admit,N),'earlyClean':(cut,dev),'late':(dev,N),'native94':(1315,N),'full':(0,N)}
ids={k:baseproto['variants'][k]for k in subjects}
neighbors={k+t:'Z8.MS256D-'+k+'-'+t+'@0.1.0'for k in variants for t in ('low','high')}
names=subjects+list(neighbors)
labels=['退出来源','双核传导','来源与传导联合','同步恶化收回','仅最近一期']
def codefiles():
    return list(src.glob('z8_mul_*.py'))+[src/(x+'.py')for x in ['z2_robustness','z1_audit_statistics','z1_audit_engine','z6_k84_r3','z8_hype_floor','z8_mx_audit']]+[root/'tools/data_center/storage.py',root/'tools/market/jm8_v11.py']
def seal(p,parents,meta):
    for t in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:assert os.environ[t]=='1'
    assert __debug__
    info=json.loads(os.environ['Z8_DAILY_RESOURCE'])
    assert info['other']==0
    p.mkdir(exist_ok=True,parents=True)
    proto=dict(strategy_id='Z8.MS256D-'+p.name,strategy_version='0.1.0',baseline=ids[B],variants=ids|neighbors,windows=windows,capital=S,costs=baseproto['costs'],parameters=dict(detail=meta,events=events),data_visibility=dict(code={u.relative_to(root).as_posix():digest(u)for u in codefiles()},parents={t.relative_to(R).as_posix():arch.verify(t)for t in parents},resources=info,clock='按冻结收盘，使用上一完成区间的成交回执、盈亏及当时已完成日级信号。前109期代理不参与开发排名。'),execution='日线近似，原倍率1.075。固定执行额，净收益按日复合。分配前已知信号，以三份冻结账本的分仓净收益及审批敞口近似，额外切换费用按实际目标差计。无分钟数据加载，无下单。',scoring='优先原倍率年化和日历最大回撤。开发锁定，四格有HYPE与抗过拟合前置否决。日级结果不可晋升。')
    arch.freeze(p,proto)
def done(p,**kw):
    arch.finish(p,dict(orders=False,promoted=False,**kw))
    f=cat/p.name/'backtest_record.json';f.parent.mkdir(exist_ok=True,parents=True)
    writer.write_frozen(f,dict(strategy_id=read_json(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=arch.verify(p))))
    print('sealed',p.name)
def sealed(p):
    if not (p/'results.json').is_file():return False
    h=arch.verify(p)
    assert read_json(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=h)
    if p!=coverage:
        info=read_json(p/'protocol.json')['data_visibility']
        for k,v in info['code'].items():assert digest(root/k)==v,k
        for k,v in info['parents'].items():assert digest(R/k/'results.json')==v,k
    return True
def fail(p):
    if not(p/'results.json').is_file():writer.write_frozen(p/'failed_run.json',dict(error=traceback.format_exc()[-2200:],protocol=digest(p/'protocol.json')))
