"""JPL18–33. Modules with no calendar signal pay for each replacement rule."""
from .z8_jpl_study_r2 import *
from . import z8_jpl_study_r2 as prior
N=folder('budget')
H=folder('half')
G=folder('middle')
halves={}
for idx,(crypto,route,ch) in enumerate([('five','simple',0),('relOnly','four',0),('volOnly','four',0),('dualM','park',0),('nonersi','four',0),('five','four',1),('relOnly','lever',0),('five','lever',1)]):
    for off,sv in enumerate(['cut','high']):
        halves[f'JPL{18+idx*2+off:02d}']=(crypto,sv,route,ch,12,0,0)
middle={}
for i,(cc,ss,tt) in enumerate([('simpleM','same','full'),('directM','same','full'),('dual','same','full'),('simpleM','trim','full'),('directM','trim','full'),('J','trim','full'),('simpleM','cut','full'),('directM','cut','full'),('dual','cut','full'),('J','high','full'),('dualM','same','profit'),('J','same','profit')]):
    middle['JPL'+str(34+i)]=(cc,ss,tt,1,12,1,1)
def newcoin(c,k):
    if k in ('five','volOnly','relOnly'):return np.load(N/f'{c}-{k}.npz')['w'].copy()
    return prior.coins(c,k)
def prepare():
    src=inspect.getsource(prior.simulate)
    src=only(src,"if third=='simple':","if third in ('simple','four','park','lever'):")
    src=only(src,'range(6) if inp.score','range(6 if third=="simple"else 4) if inp.score')
    src=only(src,"leverage=1.","leverage=1.5 if third=='lever'else 1.")
    src=only(src,"v[idx]=cap*np.tanh(inp.score[self.i0,idx])","v[idx]=min(ceiling,self.leverage*cap*np.tanh(inp.score[self.i0,idx]))")
    src=only(src,'returning=1,refund=cap','returning=int(third!="park"),refund=cap if third!="park"else 0.')
    src=only(src,'    def source0():',"""    if not vote:
        m0=ax.src53.m
        both={k:p|dict(vote=False,kind='equal')for k,p in m0.cfg.items()}
        def fixed_axis(fn):return d.locally(fn,cfg=both)
    else:fixed_axis=lambda fn:fn
    def source0():""")
    src=only(src,'        return code','        return code.replace("    axis=SimpleNamespace","    ax=fixed_axis(ax)\\n    axis=SimpleNamespace")')
    src=only(src,'wat=SimpleNamespace(source=source0)','wat=SimpleNamespace(source=source0),fixed_axis=fixed_axis')
    ns=dict(globals(),coins=newcoin)
    exec(compile(src,'<JPL short portfolio>','exec'),ns)
    return ns['simulate']
small=prepare()
def run(half):
    f,grid=(H,halves) if half else (G,middle)
    note=dict(stage='看到分项损失后比较结构与信号同时减半版，另保留保收益中间版。',source=verify(N),rules='five为五项，relOnly或volOnly加回一个单币约束。nonersi为价格、持有、背离、共同、轮换及双尾损，同组双尾计一个结构。simple为原六标的月度正分及强度，保留小样本步进和自动退还。four仅四个长历史标的，去SPCX与ANT，park保留未用预留不退款，lever沿用1.5倍许可取严。由三周期投票改双核心各半增强，基础调拨与硬限制不改；常数不计主动信号。首单限价或WXC15删去时仅保留对应基础执行。',count='结构40信号71。C为5/5、6/6、6/7或7/7，V减半版9/12，T simple为3/4，four与lever为2/3，park为1/2。R为3/5或4/7。计数不含冻结上游。重点18/19，分别搭SV37-half与SV38-gross95。中间版本专为保收益，按实际删减计。')
    seal(f,f.name.split('_')[0],grid,note)
    boot();idx=[]
    for k,p in grid.items():
        for c in cost:
            a=small(c,p);v=a['nav'];b=a['cal'];g=f'{c}-{k}.npz'
            store(f/g,**a);idx.append(dict(key=k,cost=c,file=g))
            print(k,c,round((v[-1]/size)**(365.25/(len(b)-1))-1,4),round(max(1-b/np.maximum.accumulate(b)),5),flush=True)
    rowsave(f,'index.csv',idx);finish(f,dict(paths=len(idx),orders=False,forward=0));print(verified(f))
if __name__=='__main__':run(sys.argv[1]=='half')

