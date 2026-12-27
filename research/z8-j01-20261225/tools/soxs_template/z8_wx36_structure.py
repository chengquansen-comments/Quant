"""WX36. Functional independence, temporal reliability and program metadata."""
from .z8_wx35_decision import *
from . import z8_wx35_report as hist,z8_wx35_measure as basis
def dest36(s):return R/('z8-'+s+'_20261227')
A36=dest36('wx36-structure');B37=dest36('wx37-transfer');trial=dest36('wx37-repair');report36=dest36('wx37-review')
bands=[5,21,42]
phases36=[('pre',0,982),('post',982,1300)]
def protocol36():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX36-structure',strategy_version='1.0.0',
     variants={'Z8.WX36-'+k+'@1.0.0':k for k in ['rank','exposure','account','other','combined','within','drop','sensitivity']},
     data_visibility=dict(sources={q.name:verified(q)for q in [A,B,hist.C,hist.X,hist.Y,study,folder]},script=digest(Path(__file__)),basis=digest(Path(basis.__file__))))
    p['parameters']=dict(study='先判断五行指标是否各自提供不同信息，再判断同一能力下一窗口是否延续，最后检验既有JD03修复期诊断。已见历史，不改正式策略。沿用WX35主指标，水为配平减仓及时率差，木火为修复和扩张日到下一收盘相对对数贡献均值，土为日历回撤均方根下降，金为最差5%日均损失下降。大为好。缺失不填零。',
       support='51个版本含基准J01，入篮前权益有49条不同路径。剔除J01后50项按原研究系列分组，JF34P并回JF33；排除已归档单币特例。双成本不合并为两个独立验证。固定周期63、126、252，从各段两端独立切完整窗口，不跨入篮。主窗口126，前后完整历史最多7和2段，252后段仅1段。每段保留快慢线5/21、21/63、42/126。其他尺度只反证。',
       independence='50候选每期横截面逐项中秩。按家族等权计算原始秩相关、控制加密/V7/第三仓平均名义与换手后的残差相关、家族内相关。五维相关矩阵特征值按平方和计算有效维数。整家族留出，以其他家族预测留出项当期得分，训练折标准化，岭惩罚固定0.2。分别用敞口换手、另四行、二者合并及加收益对照。R²以训练均值为零基准，允许为负。属于同期可替代性诊断，不能用来下单。算每个家族撤回后的相关范围。不得把不相关直接当作有用。',
       stability='比较入篮前后、相邻同长度窗口、同一期不同尺度的候选排序和同向率。报告每段数量、独立家族等权与同阶段去相同路径。比较只针对可测量指标，少于四个完整窗口不视为可靠。')
    p['scoring']='不按排名删除职责。若两段两成本均有明显同向相关且整族留出可重建，提示重复计分。独立性、滚动一致性、样本外指导和正式验收分开。'
    return p
def mid(x):
    y=np.sort(x)
    return (np.searchsorted(y,x)+np.searchsorted(y,x,side='right'))/2/len(y)
def weights(g):
    w=np.array([1/(g==v).sum()for v in g]);return w/w.sum()
def norm(x,w):
    z=x-w@x
    return z/np.sqrt(w@(z*z)).clip(min=1.e-12)
def corr(x,w):
    z=norm(x,w)
    return z.T@(w[:,None]*z)
def fit(x,y,w,b):
    m=w@x;u=x-m;s=np.sqrt(w@(u*u)).clip(min=1.e-9)
    u=u/s;z=w@y
    return z+((b-m)/s)@np.linalg.solve((u.T*w)@u+.2*np.eye(x.shape[1]),(u.T*w)@(y-z))
def predict(x,y,g):
    f=np.zeros(len(y));ref=np.empty(len(y))
    for key in np.unique(g):
        test=g==key;w=weights(g[~test])
        f[test]=fit(x[~test],y[~test],w,x[test]);ref[test]=w@y[~test]
    w=weights(g);return 1-(w@((f-y)**2))/max(1.e-14,w@((ref-y)**2))
def families(keys):
    tags={r['key']:r['tag']for r in data(folder,'index')}
    return np.array(['jf33'if tags[k]=='jf34p'else tags[k]for k in keys[1:]])
def matrices(Z,m,l,h,b):
    v=measures(Z,m,l,h,b);n=len(Z['ref'])//2
    for j,k in enumerate(['crypto','v7','third']):v[k]=Z['book'][:,l:h,[6,7,5][j]].mean(1)/75000
    vals=columns+['crypto','v7','third','turn','net','peak','gross']
    result=np.stack([v[k].reshape(2,n)[:,1:]for k in vals],axis=-1)
    return result
def analyze(z,g,tag,cross,summary,removal):
    if not np.isfinite(z[:,:5]).all():return
    x=np.column_stack([mid(v)for v in z.T]);w=weights(g)
    other=x[:,5:9];r=x[:,:5];e=norm(other,w);f=r-w@r
    beta=np.linalg.lstsq(e*np.sqrt(w[:,None]),f*np.sqrt(w[:,None]),rcond=None)[0]
    resid=f-e@beta;within=r.copy()
    for k in np.unique(g):within[g==k]-=r[g==k].mean(0)
    for kind,a,wt in [('rank',r,w),('pooled',r,np.ones(len(g))/len(g)),('partial',resid,w),('within',within,w)]:
        cc=corr(a,wt);eff=np.trace(cc)**2/np.sum(cc**2)
        for i in range(5):
            for j in range(i+1,5):
                cross.append(dict(**tag,mode=kind,left=columns[i],right=columns[j],rho=cc[i,j],dimensions=eff))
    if tag['span']!=0:return
    for j,key in enumerate(columns):
        rest=np.delete(r,j,axis=1);y=r[:,j]
        summary.append(dict(**tag,role=key,exposure=predict(other,y,g),others=predict(rest,y,g),combined=predict(np.c_[other,rest],y,g),withNet=predict(np.c_[other,rest,x[:,9]],y,g)))
    if tag['band']==21:
        for fam in np.unique(g):
            keep=g!=fam;q=corr(r[keep],weights(g[keep]))
            for i in range(5):
                for j in range(i+1,5):removal.append(dict(**tag,omit=fam,left=columns[i],right=columns[j],rho=q[i,j]))
def run():
    A36.mkdir(exist_ok=True);freeze(A36,protocol36());print('sealed',flush=True)
    Z,m,keys=get25();g=families(keys);ds=Z['dates']
    cross=[];summary=[];rem=[];stable=[];panels=[];stored={};support=[]
    for ph,l,h in periods:
        specs=[(l,h,0,'whole')]
        if ph!='all':
            for span in [63,126,252]:
                for anchor in ['head','tail']:
                    start=l if anchor=='head'else h-(h-l)//span*span
                    specs.extend((i,i+span,span,anchor)for i in range(start,h-span+1,span))
        for a,b,length,anchor in specs:
            for band in bands:
                vals=matrices(Z,m,a,b,band)
                for c,x in zip(cost,vals):
                    tag=dict(cost=c,phase=ph,span=length,anchor=anchor,start=ds[a],end=ds[b],band=band)
                    stored[c,ph,length,anchor,a,band]=x
                    analyze(x,g,tag,cross,summary,rem)
                    if not length:
                        for key,family,v in zip(keys[1:],g,x):panels.append(clean(dict(**tag,key=key,family=family,**dict(zip(columns+['crypto','v7','third','turn','net','peak','gross'],v)))))
                    support.append(dict(**tag,complete=np.isfinite(x[:,:5]).all(),wood=sum(m['mix'+str(band)][a:b]==0),fire=sum(m['mix'+str(band)][a:b]==1)))
    for (c,ph,h,align,l,band),x in stored.items():
        choices=[]
        if band==21:
            if h:choices.append(('next',(c,ph,h,align,l+h,band)))
            if ph=='pre'and not h:choices.append(('seam',(c,'post',0,'whole',982,band)))
            for k in (5,42):choices.append(('scale'+str(k),(c,ph,h,align,l,k)))
        for kind,key in choices:
            if key not in stored:continue
            a=stored[key]
            for j,r in enumerate(columns):
                if not np.isfinite(x[:,j]+a[:,j]).all():continue
                w=weights(g);u=x[:,j];v=a[:,j]
                kend=corr(np.c_[mid(u),mid(v)],w)[0,1]
                stable.append(dict(cost=c,phase=ph,span=h,anchor=align,start=ds[l],kind=kind,role=r,rho=kend,agree=w@((u>eps)==(v>eps)),win=w@(v>eps)))
    for n,v in [('correlation',cross),('recover',summary),('omit',rem),('stability',stable),('panel',panels),('support',support)]:rowsave(A36,n+'.csv',v)
    finish(A36,dict(families=list(np.unique(g)),versions=50,forward=0));print(verified(A36))
if __name__=='__main__':run()
