"""WX37B. History-only intervention trial for the specific JD03 recovery diagnosis from WX35."""
from .z8_wx36_structure import *
from . import z8_jd01_run as jd,z8_wx24_run as prev,z8_wx24_check as core,z2_robustness as rb
ref=jd.primary[2]
tasks=['J','D','wood','flat','fire','weak','cold','short','long','small','large']
def config():
    p=read_json(A36/'protocol.json')
    p.update(strategy_id='Z8.WX37B-repair',baseline=j1,controls=[j1,ref],variants={k:(j1 if k=='J'else ref if k=='D'else 'Z8.WX37B-'+k+'@1.0.0')for k in tasks},
      data_visibility=dict(source={q.name:verified(q)for q in [A36,hist.C,jd.inp,jd.runpath,jd.scan]},script=digest(Path(__file__)),engine=digest(Path(jd.__file__))))
    p['parameters']=dict(hypothesis='直接落实WX35事前给出的研究方向：JD03在木阶段落后，若原加密减仓不变，修复时允许提前恢复半步能否比相同剂量均匀放松更有效，且不破坏原土金？不根据本轮结果更换主题。',
       support='历史减幅保持不变的有仓受限日，主周期无HYPE修复13日、有HYPE仅5日。须排除继续警报和重复加密信号，实际机会可能更少。稀疏信号只给半步2.5个原目标百分点，单次最多一次，不增加到正式允许目标以上。',
       method='按JD03原三周期信号、原减仓日与原恢复日运行。过去252期预热。只在已有折扣、折扣当日不变、没有当日顶部再警报、日线已更新时，若处于外部双核心修复阶段，提前恢复2.5个百分点上限。维持至原折扣变化或再警报即结束，不在原恢复日重复追加。若再警报，优先原控制。另按1.25与3.75点、5/21和42/126尺度、仅扩张、仅转弱、仅收缩做反证。均摊版每次重新估计过去原受限日中提前恢复实际生效的比例，同样按原可释放日分摊；不宣称事前精确等名义。后验精确等目标剂量另作对照。四币同规则。仅研究，未改正式策略。',
       inputs='入口仅原JD03上游目标、同日已完成状态和原逐期分配，库存与第三仓连续。按两成本复现J01与JD03全历史及主要压力情景。主比较只验证修复诊断，不从反证中挑最佳。',
       audit='126/252首尾、6/8块PBO、DSR、年度、额外延迟一日、减仓半量、受阻、保持收益和尾损、压力、日历回撤、各阶段贡献及按等总平均名义的归因比较。仍为已见历史。')
    p['execution']='固定7.5万U、纽约日线共同收盘，采用J01原345与分钟成交、V7日代理、第三仓开盘代理。状态从当日收盘后用于下一期。'
    p['scoring']='诊断有用须两档与两个阶段均优于JD03和均摊，木改善，净收益不降、土金及峰值压力不恶化；同时对正式J01比较。不推定其他阶段有效，无独立前瞻不晋级。'
    return p
def control(lim,why,dt,reg,stage,amount=.025):
    active=False;delta=np.zeros(len(lim));eligible=np.zeros(len(lim),bool);count=0
    for i in range(252,len(lim)):
        if lim[i]>=1-1.e-9 or lim[i]!=lim[i-1] or why[i]!=0:
            active=False;continue
        if dt[i]==dt[i-1]:
            delta[i]=delta[i-1];continue
        eligible[i]=True
        if not active and reg[i]==stage:active=True;count+=1
        if active:delta[i]=amount
    return delta,eligible,count
def scheduled(c,m):
    x=jd.arrays(c);lim=x['lim'][jd.allkeys.index(ref),:,0]
    rows=data(jd.inp,'changes');reason={r['day']:int(r['reason'])for r in rows if r['key']==ref and r['cost']==c}
    why=np.array([reason.get(day,0)for day in jd.du.dates])
    dt=np.array([r['cut']for r in data(jd.st.arc.out,'main_frames')][:len(lim)])
    features=dict(np.load(jd.scan/'features.npz'))
    lim0,why0=jd.policy(features,'crypto','multi',0,x['dyn25'][jd.allkeys.index(ref)],dt)
    np.testing.assert_allclose(lim,lim0);np.testing.assert_array_equal(why[:-1],why0[:-1])
    signals={'D':lim,'J':np.ones_like(lim)};counts=[]
    for k in tasks[2:]:
        band=5 if k=='short'else 42 if k=='long'else 21
        n={'fire':1,'weak':2,'cold':3}.get(k,0);amount={'small':.0125,'large':.0375}.get(k,.025)
        def build(end):
            x,e,s=control(lim[:end],why0[:end],dt[:end],m['mix'+str(band)][:end],n,amount)
            if k=='flat':
                total=np.cumsum(x);den=np.cumsum(e);total0=0.;den0=0
                for i in range(252,end):
                    if dt[i]==dt[i-1]:x[i]=x[i-1];continue
                    x[i]=total0/den0 if e[i]and den0 else 0.
                    den0=den[i];total0=total[i]
            return x
        delta=build(len(lim))
        for t in [504,982,1130]:np.testing.assert_array_equal(delta[:t],build(t))
        v=lim+delta
        assert (v<=1+1e-12).all()and not np.any(delta[why0!=0]>1.e-10)
        signals[k]=v
        for ph,l,h in periods:
            flag=delta[l:h]>eps
            counts.append(dict(key=k,cost=c,phase=ph,days=flag.sum(),groups=int(sum(flag&~np.r_[False,flag[:-1]])),amount=delta[l:h].sum()))
    return signals,counts
def replay(c,r,s):
    a=jd.arrays(c);x={n:v[jd.allkeys.index(ref)] for n,v in a.items()}
    x['lim']=np.repeat(r[:,None],4,axis=1)
    fn=jd.locally(jd.engine,arrays=lambda _: {n:v[None]for n,v in x.items()},allkeys=[j1],attr=[])
    y=fn(c,j1,s);v=jd.diagnostics(y,c,75000)
    return dict(nav=y.nav,cal=y.calendar,book=v['book'],limits=r)
def run():
    trial.mkdir(exist_ok=True);freeze(trial,config());print('sealed',flush=True)
    jd.boot(jd.state());m=dict(np.load(study/'clock.npz'));counts=[]
    for c in cost:
        sig,details=scheduled(c,m);counts+=details
        for case in ['normal','delay','half','stuck']:
            for key in tasks if case=='normal'else ['J','D','wood','flat']:
                a=replay(c,sig[key],case)
                if key in ['J','D']:
                    for n in ['nav','book','cal']:np.testing.assert_allclose(a[n],core.load(c,key,case)[n],atol=1.e-9)
                store(trial/f'{c}-{case}-{key}.npz',**a)
            print(c,case,flush=True)
    rowsave(trial,'counts.csv',counts)
    finish(trial,dict(orders=False,forward=0));print(verified(trial))
if __name__=='__main__':run()
