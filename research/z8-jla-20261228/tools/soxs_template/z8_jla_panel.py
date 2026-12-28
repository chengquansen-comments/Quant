"""JLC61. Four-factor counterfactual design; no new market thresholds."""
from .z8_jla_basis import *
from . import z8_jlv_ledger as loan
from .z8_jyp06_replay import compare
dimensions=['crypto','semi','votes','third']
origin9=('same','exact','original','score')
grid=list(itertools.product(['same','breakonly'],['exact','cool','spread'],['original','ends','long'],['score','face']))
prior={origin9:parent,('same','exact','original','face'):'JLC24'}
for key,a in whole8.items():
    if (*a,'face')in grid:prior.setdefault((*a,'face'),key)
ident={a:prior[a] if a in prior else 'JLC61-F'+str(i+1).zfill(2) for i,a in enumerate(grid)}
family9={k:a for a,k in ident.items()}
newkeys=[k for k in family9 if k not in prior.values()]
archives=[path9('panel'+str(i))for i in range(3)]
def shape9(k):
    c,v,b,t=family9[k]
    groups=20-int(v!='exact')
    sig=32-int(c=='breakonly')-{'exact':0,'cool':2,'spread':1}[v]-int(t=='face')
    return dict(groups=groups,signals=sig,inside=1)
def siblings(k):
    a=family9[k]
    return [ident[b]for b in grid if sum(x!=y for x,y in zip(a,b))==1]
def src9(k):return archives[list(family9).index(k)%3]
def history9(c,k):
    if k=='JLC24':return last7.look(c,k)
    if k==parent:return ledger(c,parent)
    return prev.readall(c,k)
def score_engine():
    body=only(inspect.getsource(loan.allocate),"runner(c,(cr,se,'face')","runner(c,(cr,se,'score')")
    env=dict(vars(loan));exec(compile(body,'<frozen original sizing>','exec'),env)
    return env['allocate']
by_score=score_engine()
def run9(c,a,s='normal',scale=None):
    return (by_score if a[3]=='score'else loan.allocate)(c,a[:3],s,scale)
def view9(c,k,s='normal'):
    if k in family9 and s=='normal':
        return dict(np.load(src9(k)/f'normal-{c}-{k}.npz'))
    return read9(c,k,s)
criteria9=dict(primary=trio,prior={k:prior[a]for a,k in ident.items()if a in prior},
 count={k:shape9(k)for k in family9},neighbors={k:siblings(k)for k in trio},
 aim='事后归因，完整覆盖加密相对弱势降档开关、半导体原方向与保留顶部的两种防守、三窗/两窗/长窗增强、第三仓按强度或按本金。原全部参数和分步审批不变。比较同一状态下的单独效果与交互，剥离资金回流影响。若收益仅依赖一个行情段、增加总名义或执行缺口则否定。无新阈值。信号支持沿用上一轮已冻结覆盖。原加密背离与放量只在入篮前有实际触发，第三仓从不提前释放未退本金。',
 facts='same为JLR96原加密，breakonly仅取消相对弱势低档，保留放量、背离和暂停。exact为原guarded，cool保留原顶部锁定且统一半仓或现金，spread保留原顶部、弱势和过热切换SPY。original/ends/long分别63/126/252、63/252、仅252期。score沿用boost，face按批准本金。所有组合保留原1.075倍、12期均龄、旧仓净义务与80/95硬审批。',
 method='每一条相对JLR96的变化以四项所有顺序的平均边际贡献分摊，独立计算两档Calmar、较低一档Calmar、对数终值、回撤和重亏次数、天数、名义，贡献须与实算差额守恒。全部36格作同窗、分段、分年、13段、现金配平和暴露控制。新格只作诊断，不自动选优。三主项复核实际匹配、单移、两种半量、去布油、换仓阻塞、94期原生与对两基准的区段撤回。另做每个事件段连续恢复母版的完整政策重演。既往640项加新编号去重，非独立前瞻。')
def execute(i):
    out=archives[i];keys=list(family9)[i::3]
    try:
        lock9(out,'factor'+str(i),family9,criteria9|dict(batch=keys),[prev.auditdir,prev.reportdir,follow,P8,sm,cy,support,S7,V7,D5,*part8,last7.auditdir])
        boot();rows=[]
        for k in keys:
            for c in cost:
                x=run9(c,family9[k])
                if k not in newkeys:compare(x,history9(c,k))
                name=f'normal-{c}-{k}.npz';store(out/name,**x)
                rows.append(dict(key=k,cost=c,file=name,repeated=int(k not in newkeys)))
                print(k,c,k not in newkeys,round(x['nav'][-1]/size,3),flush=True)
        rowsave(out,'index.csv',rows);finish(out,dict(orders=False,forward=0));print(verified(out))
    except Exception as e:record_failure(out,e);raise
if __name__=='__main__':execute(int(sys.argv[1]))

