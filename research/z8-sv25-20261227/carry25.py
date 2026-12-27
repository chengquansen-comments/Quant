"""SV25–27. Pair each sequential V7 leg with J01 using the archived funding schedule."""
import lean_r2 as a
import hashlib
firstpass=a
from baseline import *
import measure13 as meas
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import os,time
import replay_r2 as sv
from replay_r2 import s,f,du,jm,wx
from types import SimpleNamespace as NS
from functools import lru_cache
from tools.soxs_template.z1_risk_budget_study import fund
from tools.soxs_template import z3_short_lots as tier

targetdir=firstpass.combo
source5=a.single;ref1=sv.out
funding=R/'z2-daily-overlay-filter_20261205'
ledger=R/'z2-baseline-transfer-audit_20261219'
J=s.base
def version(k):return J if k==V else a.paired(k)
K=version(a.K);A=version(a.A);F=version(a.F);T=version(a.T);C=version(a.D);BASE=version(a.B)
keys=list(dict.fromkeys(map(version,a.family)))
included=list(dict.fromkeys(map(version,[*a.rules,a.parent.singles[2],a.parent.singles[3]])))
stages=list(dict.fromkeys([J,BASE,K,A,T,F,C,version(a.E),*map(version,[a.collapse(q)for q in ('shortSOXX','shortSMH','longSOXX','longSMH','onlySOXX','onlySMH','noReversal','noExtension','flat','daily','lean','three','two')])]))
def protocol():
    refs={d.name:hashes(d) for d in (sv.daily,source5,ref1,sv.prior,sv.solo,a.prior,ledger,funding,du.inputs.out)}
    for name,h in load(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/name)==h
    reg=wx.registration.configuration()
    assert reg['strategy']==J and not reg['orders_enabled']
    src=[Path(__file__),Path(s.__file__),Path(sv.__file__),Path(a.__file__),Path(a.a.__file__),Path(meas.__file__),Path(sv.robust.__file__)]
    return dict(strategy_id='Z8.SV25-27-portfolio',strategy_version='0.1.0',baseline=BASE,controls=[BASE,J],variants={version(k):k for k in [*a.rules,a.parent.singles[2],a.parent.singles[3]]},
        capital={'normal':100000,'fixed':75000,'native':75000},costs={'main':.001,'stress':.003},windows=[main_day,'2025-09-05','2026-07-29','2026-12-10'],
        parameters=dict(primary=K,secondary=A,sequence=stages,family=keys,events=a.events,neighbors=list(map(version,firstpass.near)),earth=F,plain=T,exact=C,scenarios=['normal','fixed','native','lag','lag2','delay','half','partial','stale','SOXX','SMH','omit','year','remove3','walk','stuck','thin','cross5','overlap'],
          note='原V7与SV12为两套对照。只用实际调资时钟和当日保护比例，吸收新路径。SV25逐日对账，SV26预定主版为local，SV27从初始化即合并的版本按同窗独立增长率比较，非中途换仓。旧族正常路径按归档哈希复用，输入完全一致时显式记录别名。'),
        execution='保留原动态币信号与报价、上游实际日级保护时刻、原双核份额、分档风险规则、原195及351函数。换入候选四腿产生的V7开盘/收盘、仓位，按原历史调资时刻和费率复算。共同日原始额度及保护比例按原标的时点锁定。加密实物和第三仓重算，V7长窗用新净收益及新名义；94期原生用历史合约成交。复利另对7.5万固定归位。分钟只执行。无交易授权。',
        data_visibility=dict(parent=refs,source={p.name:digest(p)for p in src},registration=reg['source'],previous='ba2e89d19edb1144a6e1747ec69c2c369a8ea20b'),
        scoring=load(source5/'protocol.json')['scoring'])
def prepare():
    aux,paths=meas.reader(source5)
    ds=aux['dates'].tolist()[-1301:]
    protection=load(funding/'ledger.json')['z2-daily-overlay-01@0.1.0']
    raw=load(ledger/'ledger.json')
    result=dict(dates=ds);terms=[]
    def recover(c,item):
        x=item['x'][-1301:];e=item['exposure'][-1301:]
        opg=np.r_[0,x[1:,3]*x[:-1,7]/x[1:,7]*(1-x[1:,5]/x[1:,1])]
        units=1.;cash=0.;nav=[];gross=[];pos=[];charges=[]
        for i,day in enumerate(ds):
            fee=0.
            for op in [True,False]:
                price=x[i,int(op)];g=opg[i] if op else x[i,2]
                if (day,op) in mapping:
                    inv,cash,_,charge=fund(units*price,cash,mapping[day,op],g,rate)
                    units=inv/price;fee+=charge
            equity=units*price+cash
            nav.append(equity);gross.append(g*units*price/equity);pos.append(e[i]*units*price/equity);charges.append(fee)
        return np.array(nav),np.array(gross),np.array(pos),np.array(charges)
    for c in costs:
        rate={'main':.001,'stress':.003}[c]
        mapping={}
        for q in protection[c]['normal_orders']['v7']:
            stamp=dt.datetime.fromtimestamp(q['timestamp']/1000,tz=dt.timezone.utc)
            assert (stamp.hour,stamp.minute) in [(13,30),(14,30),(20,0),(21,0)]
            day=stamp.date().isoformat()
            mapping[day,stamp.minute==30]=q['target']
            terms.append(dict(cost=c,day=day,timestamp=q['timestamp'],target=q['target'],clock='open' if stamp.minute==30 else 'close'))
        assert len(mapping)==len(protection[c]['normal_orders']['v7'])
        nav,g0,e0,ch=recover(c,paths[c,V,'normal'])
        mm=np.asarray(raw[c]['marks'])[-1301:,1,:]
        assert raw[c]['dates']==ds
        np.testing.assert_allclose(nav,mm[:,0],rtol=1e-10)
        np.testing.assert_allclose(g0,mm[:,1],atol=1e-10)
        with np.load(sv.daily/(c+'.npz'))as z,np.load(sv.solo/(c+'.npz'))as w:
            share=w['share'][:,1]
            np.testing.assert_allclose(z['unit'],np.diff(nav)/nav[:-1],atol=1e-10)
            np.testing.assert_allclose(e0[:-1]*z['budget'][:,None]*1.05*z['mult'][:,None],z['reference'],atol=1.e-10)
        with np.load(sv.prior/'paths.npz')as z:raw0=z[c]
        prior=e0*share[:,None]*1.05
        guard=np.divide(raw0[:,4:],prior,out=np.zeros_like(prior),where=abs(prior)>1.e-11)
        assert np.min(guard)>-1e-9 and np.max(guard)<1.+1e-9
        result[c+'raw']=raw0;result[c+'ratio']=guard;result[c+'share']=share
        result[c+'net']=np.diff(nav)/nav[:-1];result[c+'v7']=nav;result[c+'g']=g0
        for (cc,key,case),item in paths.items():
            if c!=cc or case=='early' or version(key)not in included:continue
            v,g,e,costs0=recover(c,item)
            if key==a.B and case=='normal':result[c+'sv12']=v
            weights=raw0.copy()
            weights[:,4:]=e*share[:,None]*1.05*guard
            unsupported=(abs(prior)<1e-11)&(abs(e)>1e-10)
            assert not unsupported.any(),(key,c,case,int(unsupported.sum()))
            if key==V and case=='normal':np.testing.assert_allclose(weights,raw0,atol=1e-11)
            credit=(np.diff(v)/v[:-1])*share[:-1]*1.05
            pack[c,version(key),case]=(weights,credit)
    save(targetdir,'clock',terms)
    return result
pack={}
def boot(state,plans):
    global pack
    pack=plans;f.boot(state)
def calc(job):
    c,k,sc,kind=job
    fp=targetdir/'parts'/(c+'_'+k.split('@')[0]+'_'+sc+'.npz')
    stamp=digest(targetdir/'protocol.json')
    if fp.is_file():
        with np.load(fp)as z:
            assert z['hash'].item()==stamp
            return {n:z[n] for n in z.files if n!='hash'}
    w,semi=pack[c,k,kind]
    if sc=='native' and not hasattr(s.nt,'tape'):s.v31.prepare_native()
    orig=du.control[c]['dyn25'];fee=du.ctx[c,'funded'].fee
    if k==J and kind=='normal':
        np.testing.assert_allclose(orig,w,atol=1e-11)
        np.testing.assert_allclose(du.clock[c][1],semi,atol=1.e-11)
        w=orig;semi=du.clock[c][1]
    controls={cc:dict(x)for cc,x in du.control.items()};controls[c]['dyn25']=w
    clocks=dict(du.clock);clocks[c]=(w,semi)
    env=NS(**(vars(du)|dict(control=controls,clock=clocks)))
    driver=jm.locally(s.run,du=env)
    mode=sc if sc in ('native','fixed') else 'compound'
    action=sc if sc in ('stuck','thin','cross5','overlap') else 'normal'
    p=driver(c,J,action,mode=mode)
    # Maintain the legacy turnover proxy, plus the change in observed V7 target turnover.
    if mode!='native':
        scale=(1-p['book'][:,0])*p['book'][:,11]
        delta=abs(np.diff(w[:,4:],axis=0)).sum(1)-abs(np.diff(orig[:,4:],axis=0)).sum(1)
        p['turn']=p['turn']+np.r_[0.,delta[:-1]]*scale
    if k==J and kind=='normal':
        idx=next(q['index']for q in load(ref1/'index.json')if q['cost']==c and q['key']==J and q['scenario']==('normal' if sc in ('lag','delay')else sc))
        with np.load(ref1/'paths.npz')as z:
            for fld in ['nav','cal','target','held','legs','book']:
                np.testing.assert_allclose(p[fld],z[str(idx)+'_'+fld],rtol=1.e-10,atol=1.e-7)
    if k==BASE and sc in ('normal','fixed','native'):
        arch=a.prior
        idx=next(q['i']for q in load(arch/'index.json')if q['cost']==c and q['key']==k and q['case']==sc)
        with np.load(arch/'paths.npz')as z:
            for fld in ['nav','cal','target','held','legs','book']:
                np.testing.assert_allclose(p[fld],z[str(idx)+'_'+fld],rtol=1.e-10,atol=1.e-7)
    keep={m:p[m]for m in ('nav','cal','legs','gross','turn','book','held','target','fees','filled')}
    a.a.npstore_path(fp,hash=stamp,**keep)
    return keep

def run():
    freeze(targetdir,protocol())
    print('frozen',digest(targetdir/'protocol.json'),flush=True)
    aux=prepare();ds=aux['dates'];state=f.prepare()
    tasks=[(c,k,'normal','normal')for k in included for c in costs]
    for c in costs:
        for k in stages:
            tasks.append((c,k,'fixed','normal'))
        tasks.extend((c,k,t,t)for cc,k,t in pack if cc==c and k in (K,A,T,BASE,J) and t!='normal')
        tasks.extend((c,k,t,'normal')for t in ['stuck','thin','cross5','overlap']for k in (J,K,A,T,BASE))
    tasks.extend((c,k,'native','normal')for c in costs for k in stages)
    assert len(set(q[:3]for q in tasks))==len(tasks)
    index=[];start=time.time()
    new=set(map(version,a.rules))
    archived=[];todo=[];aliases=[];signature={}
    for c,k,sc,kind in tasks:
        if k not in new:
            archived.append((c,k,sc,kind))
            continue
        w,semi=pack[c,k,kind]
        token=(c,sc if sc in ('native','fixed','stuck','thin','cross5','overlap')else 'normal',
              hashlib.sha256(w.tobytes()+semi.tobytes()).hexdigest())
        if token in signature:
            aliases.append(((c,k,sc,kind),signature[token]))
        else:
            signature[token]=(c,k,sc,kind)
            todo.append((c,k,sc,kind))
    loc={}
    def add(job,x,src):
        i=len(index);c,k,sc,kind=job
        loc[job]=i
        index.append(dict(i=i,cost=c,key=k,case=sc,source=kind,origin=src))
        for name,v in x.items():
            if sc in ('normal','fixed','native','stuck','thin','overlap','cross5','half','delay','lag','lag2','partial','stale','SOXX','SMH') or name in ('nav','cal','gross','legs','turn'):
                aux[str(i)+'_'+name]=v
        if i%20==0:print(i,round(time.time()-start),flush=True)
    print('tasks',len(todo),'prior',len(archived),'duplicate',len(aliases),flush=True)
    plans={(c,k,t):pack[c,k,t] for c,k,sc,t in todo}
    with ProcessPoolExecutor(int(os.environ.get('SV_WORKERS','3')),initializer=boot,initargs=(state,plans))as pool:
        for job,x in zip(todo,pool.map(calc,todo)):add(job,x,'new')
    for job,src in aliases:
        i=str(loc[src])+'_'
        add(job,{n[len(i):]:v for n,v in aux.items()if n.startswith(i)},'same:'+str(loc[src]))
    for prev in (a.prior,):
        old={(q['cost'],q['key'],q['case']):q['i']for q in load(prev/'index.json')}
        with np.load(prev/'paths.npz')as old0:
            for job in archived:
                if job in loc or job[:3] not in old:continue
                i=str(old[job[:3]])+'_'
                add(job,{n[len(i):]:old0[n]for n in old0.files if n.startswith(i)},prev.name)
    assert len(index)==len(tasks)
    npstore(targetdir,'paths',**aux);write_frozen(targetdir/'index.json',index)
    print('completed',len(index))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (targetdir/'protocol.json').exists() and not(targetdir/'failed_run.json').exists():
            write_frozen(targetdir/'failed_run.json',dict(protocol_sha256=digest(targetdir/'protocol.json'),error=str(exc)[:340]))
        raise
