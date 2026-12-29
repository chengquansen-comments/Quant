"""MS13–16. Immutable pairing and confirmatory tests, no model fitting."""
from . import z8_ms_audit_r2 as ms,z8_ms_book as book,z8_r10_book_r1 as proxy
from .z8_ms_study import (np,Path,ROOT,json,sys,math,time,digest,freeze,finish,verify,read_json,writer,
 atomic_write,tab,fail,rec,z,eng,j,rt,COST,N,CUT,LAUNCH,S,dates,days,spans,blocks,a,api,m,rb,lru_cache,ProcessPoolExecutor,pressure28,h)
from datetime import datetime,timezone
from .backtest_catalog import catalog_lock
X=ROOT/'z8-ms13-16_20261229'
D=X/'01-contract';P=X/'02-counterfactual';Q=X/'03-evaluation'
CAT=ROOT.parent/'backtest_catalog'/X.name
seal0='720ad888d2e61b13bfc6be6631c1d72537bb3b27333b36c0d9cea21357f6bcb1'
pairs={'A':'07-47','B':'07-50','C':'10-47','D':'10-50'}
id0={'A':'Z8.MS01@0.1.0','B':'Z8.MH50-MX07@0.1.0','C':'Z8.MS12B@0.1.0','D':'Z8.MS02@0.1.0',
     '03A':'Z8.MS03A@0.1.0','03B':'Z8.MS03B@0.1.0','R':h.reg.ID,'JLR96':h.old.ID}
bindings=dict(research_master=id0['D'],post_reference=id0['A'],watch=[id0['03A'],id0['03B']],
              formal_controls=[id0['R'],id0['JLR96']],production=False,orders=False,promotion=False)
def check(p):
    for n,s in read_json(p/'protocol.json')['data_visibility']['scripts'].items():
        assert digest(Path(__file__).with_name(n))==s,n
    return verify(p)
def lock(folder,tag,inputs,tests,versions=None):
    folder.mkdir(exist_ok=True,parents=True)
    seal={p.relative_to(ROOT).as_posix():verify(p)for p in inputs}
    code={p.name:digest(p)for p in sorted(Path(__file__).parent.glob('z8_msf_*.py'))}
    freeze(folder,dict(strategy_id='Z8.MS'+tag,strategy_version='1.0.0',baseline=id0['D'],
      variants=versions or id0,controls=bindings,windows={k:[dates[l],dates[r],r-l]for k,(l,r)in spans.items()},
      capital=75000,costs=dict(main=.001,stress=.003),parameters=tests,
      data_visibility=dict(parent=seal,scripts=code,binding=seal0,visible='纽约共同收盘与 UTC20 日线，按原协议短市截点。前109期沿用现货及ETF代理，后1300期承接冻结路径。'),
      execution='固定执行规模，指数复利。加密345、V7原成交、第三仓次开，在途、旧仓、仓龄和压力均连贯计算。首日归一化及重置高水位。日内数据仅用于原结算。全为已见历史。',
      scoring='固定比较不再择优。主压较低共同收盘Calmar优先，日历最大回撤含周末。跨周期、去关键事件、时序外推、敞口和成本分别验证。承接 z2-robustness@1.0.0 历史失败，不将等价或归因轨迹重复计票。'))
def close(p,**result):
    finish(p,dict(forward=0,approved=False,orders=False,**result));print(p.name,verify(p),flush=True)
def frozen_inputs():
    source=ms.CAT/'MS.binding.json'
    assert digest(source)==seal0
    b=read_json(source)
    for n,v in b['seals'].items():assert ms.check(ms.X/n)==v
    for file,key in [(ms.X/'report.md','report'),(ms.CAT/'MS.html','html')]:assert digest(file)==b[key]
    h.reg.identity();h.old.identity()
    assert h.check(h.J)==read_json(h.C/'MH.binding.json')['seals'][h.J.name]
    assert verify(ms.WX)=='5c3e77e6cd3ba7d54c44ddc5639e3ff61b9c17ab5123aa7bbc9ae81309a3359c'
    assert list(np.load(ms.WX/'clock.npz')['dates'])==dates[CUT:]
    assert N==1409 and dates[0]=='2021-05-03'and dates[CUT]=='2021-10-06'and dates[LAUNCH]=='2025-09-05'
@lru_cache(32)
def get(c,k):
    if k in pairs:return h.hist(c,pairs[k])
    if k=='JLR96':k='B'
    return ms.get(c,k)
@lru_cache(18)
def raw(c,k):
    return h.raw(c,pairs[k])if k in pairs else eng.load(z.latefile(c,'B'if k=='JLR96'else k))
def series(x):return np.diff(np.log(x['nav']))
def edges():
    output=[]
    for c in COST:
        x=raw(c,'D')['assets'];y=raw(c,'A')['assets']
        if c=='main':
            for i,day in enumerate(dates[CUT:-1]):
                if x[i]!=y[i] and (not i or day[:7]!=dates[i+CUT-1][:7]):
                    output.append(dict(month=day[:7],first=day,ms02=str(x[i]),ms01=str(y[i])))
        else:
            for k,asset in [('D',x),('A',y)]:np.testing.assert_array_equal(raw('main',k)['assets'],asset)
    early=np.load(proxy.OUT/'market.npz')
    for i,day in enumerate(early['ds'][:-1]):
        if day<dates[0] or day[:7]==early['ds'][i-1][:7]:continue
        px=early['cl'][:i+1]
        winners=[]
        for t in ['price','14']:
            rank=eng.score(px,t);q=rt.best(rank)
            winners.append(rt.assets[q]if q>=0 else 'CASH')
        if winners[0]!=winners[1]:
            output.append(dict(month=str(day[:7]),first=str(day),ms02=winners[0],ms01=winners[1]))
    assert len(output)==len({o['month']for o in output})
    return sorted(output,key=lambda v:v['first'])
def groups(rows):
    out=[];last=None
    for r in rows:
        t=r['month'];i=int(t[:4])*12+int(t[5:7])
        if last is None or i>last+1:out.append([])
        out[-1].append(t);last=i
    return out
def run():
    frozen_inputs()
    rows=edges();bands=groups(rows)
    assert any('2022-01'in w for w in bands)
    tests=dict(family=pairs,events=bands,priorBlocks=blocks,cycle=[[5,21],[21,63],[42,126]],bootstrap=dict(seed=20261229,blocks=[21,63,126],draws=5000),
      objective='MS02的全窗领先能否跨阶段保留，第三仓105期排名及三币倾斜各自是否稳健。已见2022Q1算术贡献较大，追加从原库存切换排名的反证，保留全部连续分歧事件，禁止据此修改时点。',
      proof='四格平均边际和交互；连续月分歧整组切回，事件后不重置库存。主压力分别撤最大和前三正贡献，双成本并集。另做剔除布油、单期滞后、换仓阻塞、减仓半量和独立原生94期同场景比较。缩高侧重算全窗和后段平均总名义，0.001以内，最多4轮。审查双端126/252非重叠比较、年度、三个固定时钟及配对循环区块抽样，不把重叠窗口或已见历史当独立前瞻。')
    lock(D,'13',[ms.D,ms.P,ms.U,ms.Q,h.J,h.K,ms.WX,z.P,z.ten.OUT],tests)
    writer.write_frozen(D/'research.json',bindings|dict(clock='z8-window@1.0.0',first=dates[0],last=dates[-1],historical=True))
    tab(D/'disagreements.csv',rows)
    for c in COST:
        for k,n in [('A','01'),('C','12B'),('D','02')]:
            for lhs,rhs in [(raw(c,k),eng.load(ms.P/f'{n}-{c}.npz')),(get(c,k),ms.get(c,n))]:
                assert set(lhs)==set(rhs)
                for name in lhs:np.testing.assert_array_equal(lhs[name],rhs[name])
        for v,u in [('B','A'),('D','C')]:
            np.testing.assert_array_equal(get(c,v)['nav'][:LAUNCH+1],get(c,u)['nav'][:LAUNCH+1])
    close(D,episodes=len(bands),months=len(rows),aliases=3)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(D,e);raise
