"""Ten predeclared paired experiments. A separate check is sealed after each replay."""
from .z8_msv_adapter import *
from . import z8_msu_audit_r2 as audit
from .z8_msu_audit_r2 import sheet
from .z8_msu_fill_r1 import proof
from .z8_msf_design import series
family={
 '53':GateRule('semi'),'54':GateRule('joint'),'55':GateRule('coin'),
 '56':GateRule('core'),'57':GateRule('core',restore=True),
 '58':GateRule('semi',reserve=True),'59':GateRule('semi',trim=True),
 '60':GateRule('joint',trim=True),'61':GateRule('semi',release=True),'62':GateRule('joint',release=True)}
roles={'53':'逐工具只限制 V7 新增','54':'两核新增共同按比例缩减','55':'先给加密预留可申报额度','56':'两核基础需求先于增强','57':'仅对增强分步恢复','58':'为待退库存额外留空间','59':'V7 限新并分步缩减存量','60':'两核限新并分步缩减存量','61':'逐工具限新与 MS29 回收','62':'两核限新与 MS29 回收'}
centers=list(family)
for t in centers:
    for suffix,cap in [('a',.85),('b',.95)]:
        family[t+suffix]=GateRule(**(asdict(family[t])|dict(ceiling=cap)))
labels=ver|{k:f'Z8.MS{k}@0.1.0'for k in family}
Y=H/'00-design'
def folder(k):return H/f'{centers.index(k)+1:02d}-MS{k}'
def study():
    if (Y/'results.json').exists():valid(Y);return
    valid(C)
    detail=dict(title=roles,models={k:asdict(v)for k,v in family.items()},event=blocks,
      basis='每轮独立回到MS02，禁止轮间择优叠加。现金回收使用MS29。加密规则、目标生成和日级审批不变。上午挂单与分钟成交只执行已完成日线信号。双币上游参照账本与组合账本各自重新决策。按原109期代理及1300期真实市场价格模拟，分篮子重置评价高水位。',
      logic='在原95%/80%限制上，加密实际、结转与未完成买单占用总额度。V7同向取高反向相加。53仅看已持加密，额外V7逐腿缩新增。54含加密目标缺口。55先按加密80%可申报量占用，再给V7。56先申请不含增强的增量，再申请增强。57受限后首次恢复2.5个压力点，连续恢复5点，仅增强部分。58将原持仓超过目标的压力从上限扣除，最严80%。59、60原义务已超线时两核同比削减重合持仓，首次最多约2.5点、连续5点，不提前释放额度。61、62分别在53、54上联用MS29。每轮分别核查正常、换仓阻塞、延迟一期。',
      legs='全部策略沿用同一V7信号和冻结的内层结算。按已完成的申请逐工具决定外部倍率。内层订单和开盘前后净损益按实际交易的工具归属，纯现金、共享成本按决策申请绝对名义权重分担。目标为零的工具不预判次日内层交易，保留原倍率。外层按日逐腿核对认购倍率变化费用，前109期按原历史代理。不得用方向差额反推成交。',
      thresholds='90%为主档。原母版决策超85/90/95%在1300期内主成本52/29/5，压力50/30/2。单独SPY有仓只有一个共同期，不择参。所有参数扰动统一85/95%。',
      acceptance='日历回撤不增、年化不降、两成本共同收盘Calmar都提高。主线53、54及十个中心中不新增1.3倍阻塞或常规固定收盘超限且阻塞无固定收盘超限、较低Calmar最高者重点反证；如无则仍查较低Calmar最高者。首尾不重叠126/252、原14段、年度、季度、滚动及扩展504隔一日、6/8块PBO和DSR按z2-robustness@1.0.0。重点对象补加密减半、第三仓半量、原生94期、去布油、按成本撤最佳与前三及2024年11月、较高申请侧等平均名义至0.001内最多四步。逐仓等敞口全列。历史失败不豁免。无独立前瞻，不自动晋升。')
    lock(Y,'MS53-62',[B,C,old.A,old.W],detail,labels)
    done(Y,rounds=10)
@lru_cache(72)
def get(c,k):
    if k in refs:return old.view(c,k)
    path=folder(k)if k in centers else H/'11-neighbors'
    return eng.load(path/f'{c}-{k}.npz')
def sub(c,k,s='normal'):
    if k in refs:return old.resolve(k,c,s)
    folder0=folder(k)if s in ['normal','stuck','single']else H/'12-stress'
    return eng.load(folder0/(f'late-{c}-{k}.npz'if s=='normal'else f'{s}-{c}-{k}.npz'))
def low(k,ph='full'):return min(z.metric(get(c,k),*spans[ph])['calmar']for c in COST)
def worker(arg):
    c,k,location=arg
    d=Path(location);v,x,b=full(c,family[k])
    h.store(d/f'{c}-{k}.npz',**v)
    h.store(d/f'late-{c}-{k}.npz',**x,**b)
    for s in ['stuck','single']:
        x,b=late(c,family[k],s)
        h.store(d/f'{s}-{c}-{k}.npz',**x,**b)
    return c
def post(d,k):
    data=[];compare0=[];stress=[];baseOK=True;safe=True;total=0
    for c in COST:
        v=eng.load(d/f'{c}-{k}.npz')
        np.testing.assert_allclose(v['nav'],v['cal'][days],atol=1.e-9)
        for ph in ('full','pre','post','proxy','original'):
            q=compare(v,get(c,'D'),ph)
            data.append(dict(key=k,cost=c,**q))
            if ph in ('full','pre','post'):
                baseOK=baseOK and q['cm']>q['otherCM']+1.e-10 and q['cagr']>=q['otherCAGR']-1.e-10 and q['dd']<=q['otherDD']+1.e-10
        for s in ('normal','stuck','single'):
            x=eng.load(d/(f'late-{c}-{k}.npz'if s=='normal'else f'{s}-{c}-{k}.npz'))
            ref=old.resolve('D',c,s)
            st=a.stressrow(x,ref,s)
            f=x['approval'];nchg=sum((f[:,4]>0)|(f[:,8]>1.e-10))
            compare0.append(dict(key=k,cost=c,case=s,active=nchg,reduced=sum(f[:,8]>1.e-9),partial=sum(np.ptp(f[:,14:17],axis=1)>1.e-9),**st))
            for mult in (1.1,1.3,1.5):
                tests=sheet(x,mult);control=sheet(ref,mult)
                for n,u in tests.items():
                    q=audit.conditioned(u,control[n])
                    stress.append(dict(key=k,cost=c,case=s,mult=mult,stage=n,**q))
                    if n=='fixed'and mult==1.3 and s!='single':
                        total+=q['hits']
                        if q['added'] or s=='stuck'and q['hits']:safe=False
    tab(d/'comparison.csv',data);tab(d/'risk.csv',stress);tab(d/'execution.csv',compare0)
    def two(lst,field,attr,value):return '／'.join(format(q[field],'+.2%')for q in lst if q[attr]==value)
    lowval=min(v['cm']for v in data if v['phase']=='full')
    note=f"第{centers.index(k)+1}轮 {labels[k]}　{roles[k]}。较低 Calmar {lowval:.4f}。相对 MS02 全窗终值 {two(data,'relative','phase','full')}，无 HYPE 段 {two(data,'relative','phase','pre')}，有 HYPE 段 {two(data,'relative','phase','post')}。阻塞 {two(compare0,'relative','case','stuck')}，延迟 {two(compare0,'relative','case','single')}。1.3 倍固定规模收盘常规与阻塞累计超限 {total} 个情景日。"+('两档三窗保全。'if baseOK else '未同时保住两档三窗的年化、回撤和 Calmar。')+('通过本轮阻塞收盘检查。'if safe else '阻塞或新增超限未通过。')
    atomic_write(d/'review.md',(note+'\n').encode())
    print(note,flush=True)
    done(d,review=note,safe=bool(safe),allWindows=bool(baseOK),low=float(lowval))
def run():
    study()
    with ProcessPoolExecutor(2)as pool:
        for k in centers:
            d=folder(k)
            if (d/'results.json').exists():valid(d);continue
            preceding=centers.index(k)
            lock(d,'MS'+k,[Y,B,C]+([folder(centers[preceding-1])]if preceding else []),dict(model=asdict(family[k]),hypothesis=roles[k],compare='MS02、MS29、MS44、MS51、R、JLR96。日历回撤和压力独立评价。'),labels)
            try:
                list(pool.map(worker,[(c,k,str(d))for c in COST]))
                post(d,k)
            except Exception as e:fail(d,e);raise
if __name__=='__main__':run()
