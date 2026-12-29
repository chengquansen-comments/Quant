"""Five objectives, cycle attribution, evidence against selection noise. No scoring weights."""
from .z8_ms_checks import *
from . import z8_r10_book_r1 as proxy_scope
import hashlib
from itertools import combinations
failed=Q
Q=X/'04-audit-r2'
def cost_tables(t):
    return [r for c in COST for r in rec(U/f'{t}-{c}.csv')]
def logchange(x,b):return np.diff(np.log(x['nav']/b['nav']))
def phase(x,y,late,ref,clock,l,h0,n):
    # Available labels correspond to a prior close. Their next return is the outcome.
    phase=clock['mix'+str(n)][l-CUT:h0-CUT]
    gain=logchange(x,y)[l:h0]
    out={}
    for index,name in enumerate(['wood','fire','fade','decline']):
        v=gain[phase==index]
        out.update({name:float(v.sum()),name+'N':len(v),name+'Mean':float(v.mean()) if len(v)else None,
                    name+'Active':int(sum(abs(v)>1.e-10))})
    np.testing.assert_allclose(sum(out[t]for t in ['wood','fire','fade','decline']),gain.sum(),atol=1.e-10)
    return out

def five(x,y,late,ref,l,h0):
    def one(a0,b0):
        nav=a0['cal'][days[l]:days[h0]+1];r=z.ret(a0)[l:h0]
        dd=1-nav/np.maximum.accumulate(nav)
        lg=np.log1p(r);total=len(lg)//21
        peaks=lg[:total*21].reshape(total,21).cumsum(1)
        high=np.maximum(peaks.max(1),0.);keep=np.maximum(peaks[:,-1],0.)
        v=slice(l-CUT,h0-CUT)
        reserve=b0['book'][v,4]/S;old=b0['prior'][v]
        return dict(earth=np.sqrt(np.mean(dd**2)),profitHeld=keep.sum()/max(1.e-12,high.sum()),giveback=(high-keep).mean(),
          metal=-np.sort(r)[:math.ceil(len(r)*.05)].mean(),d20=sum(dd>=.2),old=b0['inv'][v,4].mean(),oldDays=sum(b0['inv'][v,4]>1.e-6),
          third=old.mean(),tied=sum(old>b0['trace'][v,16]+1.e-9),passive=np.maximum(0.,reserve-np.maximum(old,b0['third'][v])).mean(),
          fees=b0['book'][v][:,[14,16,17]].sum(),transfer=b0['book'][v,16].sum(),funding=b0['book'][v,15].sum())
    f,b=one(x,late),one(y,ref)
    row=f|{k+'Diff':v-b[k] for k,v in f.items()}
    for key,i in [('water',1),('flat',2)]:
        sl=slice(l-CUT,h0-CUT)
        values=[]
        for a0 in (late,ref):
            amt=a0['order'][sl,i:,0];done=a0['flow'][sl,i:,0]
            assert np.max(done-amt)<1.e-5
            values.append((amt,np.divide(done,amt,out=np.zeros_like(done),where=amt>1.e-9)))
        q=np.minimum(values[0][0],values[1][0])
        row[key+'Base']=q.sum()
        for tag,d in [('',0),('Ref',1)]:
            row[key+tag]=(q*values[d][1]).sum()/q.sum() if q.sum()>1.e-6 else None
        row[key+'Diff']=row[key]-row[key+'Ref'] if q.sum()>1.e-6 else None
    return row

def pbo(emit,selected):
    # Do not count exact implementation aliases as new economic trials.
    oldmat=eng.load(j.A/'combined.npz')
    rawkeys=[k for k in variants if len(k)>2]
    local=rawkeys+['01','02']
    ms={c:np.stack([z.ret(get(c,k))for k in local],axis=1)for c in COST}
    broad={c:np.c_[ms[c][:,:len(rawkeys)],np.stack([z.ret(h.hist(c,k))for k in h.allkeys],1),
         np.stack([z.ret(z.joint(c,k))for k in z.spec],1),oldmat[c]]for c in COST}
    for c in COST:np.testing.assert_allclose(ms[c][:,-2],broad[c][:,len(rawkeys)+h.allkeys.index('07-47')],atol=1.e-10)
    labels=rawkeys+list(h.allkeys)+list(z.spec)+list(oldmat['keys'])
    for scope,grid,lab in [('current',ms,local),('prior',broad,labels)]:
        for ph,l in [('full',0),('post',LAUNCH)]:
            seen={}
            for i,label in enumerate(lab):
                fp=hashlib.sha256(b''.join(np.rint(grid[c][l:,i]*1.e10).astype(np.int64).tobytes()for c in COST)).hexdigest()
                seen.setdefault(fp,i);emit('families',scope=scope,phase=ph,key=label,aliasOf=lab[seen[fp]])
            for dedup,cols in [(0,list(range(len(lab)))),(1,list(seen.values()))]:
                values={c:grid[c][l:,cols]for c in COST};keys=[lab[i]for i in cols]
                for n in [6,8]:
                    v=rb.audit.pbo(values,n,keys)
                    emit('pbo',scope=scope,window=ph,dedup=dedup,n=len(keys),blocks=n,pbo=v['pbo'],ties=sum(q['rank_fraction']==.5 for q in v['splits']))
                    for row in v['splits']:emit('folds',scope=scope,window=ph,dedup=dedup,n=n,**row)
                if dedup:
                    for k in selected:
                        for c in COST:
                            val=rb.dsr(values[c],keys.index(k),len(lab))
                            emit('dsr',scope=scope,phase=ph,key=k,cost=c,**val)
def intervention(x,b):
    diff=logchange(x,b)
    groups=[('proxy',0,CUT),*[(str(i),lo,hi)for i,(lo,hi)in enumerate(blocks)if lo>=CUT and hi<=LAUNCH]]
    start0=groups[-1][2]
    # Merge the full April-August cycle, including restoration. Split other periods by quarter.
    ranges=[('preCycle',start0,LAUNCH),('2025 fall',LAUNCH,dates.index('2025-12-31')),
          ('2026 Q1',dates.index('2025-12-31'),dates.index('2026-03-31')),
          ('2026 Apr-Aug',dates.index('2026-03-31'),dates.index('2026-08-31')),
          ('2026 Sep-Dec',dates.index('2026-08-31'),N)]
    out={name:float(diff[l:h0].sum())for name,l,h0 in groups+ranges}
    np.testing.assert_allclose(sum(out.values()),sum(diff),atol=1.e-10)
    return {k:v if abs(v)>1.e-10 else 0. for k,v in out.items()}
def test():
    for d in [D,P,U]:check(d)
    selected=chosen()
    start(Q,'audit',dict(previous=[digest(X/q/'failed_run.json')for q in ['04-audit','04-audit-r1']],focus=selected,notes='历史评价，不把同一经济路径计两次。WX35按同日同任务较小请求量配平，土金水分别核算；旧周期起点2021年10月，早109期不补时钟。对原强基线和直接父版分列。'),[D,P,U,WX,j.A,h.T])
    clock=eng.load(WX/'clock.npz')
    assert list(clock['dates'])==dates[CUT:]
    tables={}
    def emit(table,**row):tables.setdefault(table,[]).append(row)
    extras={'R':'R','B':'B','07':'07','10':'10'}
    for c in COST:
        for k in [*variants,*extras]:
            x=get(c,k)
            late=eng.load(P/f'{k}-{c}.npz')if k in variants else eng.load(z.latefile(c,k))
            np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
            late_low,over=pressure28(late,1.3,.45,.15)
            for ph,(l,h0)in spans.items():
                if k in variants:ref=short(k)
                else:ref='R'
                row=a.stat(x,get(c,ref),l,h0)
                emit('metrics',cost=c,key=k,id=names.get(k,z.ids.get(k)),phase=ph,ref=ref,start=dates[l],end=dates[h0],n=h0-l,**row)
            if k in extras:continue
            keepall=True
            for ph in ('full','pre','post'):
                l,h0=spans[ph]
                g=pick(x,get(c,short(k)),l,h0);keepall=keepall and all(g)
                emit('preserve',key=k,cost=c,phase=ph,returnOK=g[0],drawdownOK=g[1],calmarOK=g[2])
            for b in [short(k),'R','B',hosts[variants[k]['host']][:2]]:
                y=get(c,b)
                for ph in ['full','pre','post']:
                    l,h0=spans[ph]
                    v=ratio(x,y,l,h0)
                    emit('compare',cost=c,key=k,ref=b,phase=ph,**v)
                    emit('sleeveMatch',cost=c,key=k,ref=b,phase=ph,**a.matched(x,y,l,h0))
                if k not in selected and k not in aliases.values():continue
                ref=eng.load(P/f'{b}-{c}.npz') if b in variants else eng.load(z.latefile(c,b))
                for ph in ('original','dual','post'):
                    l,h0=spans[ph]
                    for band in (5,21,42):
                        emit('cycle',cost=c,key=k,ref=b,phase=ph,band=band,**phase(x,y,late,ref,clock,l,h0,band))
                    emit('five',cost=c,key=k,ref=b,phase=ph,peak=max(late_low[l-CUT:h0-CUT]),overlap=sum(over[l-CUT:h0-CUT]>=1),
                         **five(x,y,late,ref,l,h0))
                for ph in ('full','post'):
                    l,h0=spans[ph]
                    for size0 in (126,252):
                        for end in [False,True]:
                            w=rb.windows(dates[l:h0+1],x['nav'][l:h0+1],y['nav'][l:h0+1],size0,end)
                            ties=sum(abs(t['candidate']-t['baseline'])<1.e-10 for t in w['rows']if t['candidate']and t['baseline'])
                            emit('windows',cost=c,key=k,ref=b,phase=ph,length=size0,end='tail'if end else'head',
                              wins=w['wins'],count=w['count'],ties=ties,joint=sum(t['joint']for t in w['rows']),verdict=w['status'])
            if k in selected:
                y=get(c,short(k))
                for unit in ('month','quarter','cycle'):
                    vals=intervention(x,y)if unit=='cycle'else h.gains(x,y,unit)
                    emit('events',key=k,cost=c,group=unit,**rb.concentration(vals))
                    for name,value in vals.items():emit('contributions',key=k,cost=c,group=unit,period=name,gain=value)
                old=eng.load(P/f'{short(k)}-{c}.npz')
                mask=(abs(input0(c)[k][:-1]-input0(c)[short(k)][:-1]).max(1)>1.e-10)
                for i in range(N):
                    q=x['rows'][i]
                    emit('daily',cost=c,key=k,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],refnav=y['nav'][i+1],
                        crypto=q[0],semi=q[1],third=q[2],gross=q[3],turn=x['turn'][i],request=int(mask[i-CUT])if i>=CUT else 0)
                emit('support',key=k,cost=c,requests=sum(mask),episodes=h.runs(mask),
                  actual=sum(abs(late['core']-old['core']).max(1)>1.e-8),approval=sum(abs(late['goal']-old['goal']).max(1)>1.e-8))
    pbo(emit,selected)
    for k in selected:
        b=short(k)
        def find(name):return [t for t in cost_tables(name) if t['key']==k and t['ref']==b]
        odds=next(q['pbo'] for q in tables['pbo'] if q['scope']=='prior'and q['dedup'] and q['window']=='full'and q['blocks']==8)
        dsr={q['cost']:q for q in tables['dsr'] if q['scope']=='prior'and q['key']==k and q['phase']=='full'}
        wins={c:{str(q['length'])+'-'+q['end']:dict(status=q['verdict']) for q in tables['windows'] if q['phase']=='full'and q['ref']==b and q['key']==k and q['cost']==c}for c in COST}
        adj=[t+k[-1]for t in peer[k[:2]]]
        improved=lambda q:all(z.metric(get(c,q))['calmar']>z.metric(get(c,b))['calmar']+EPS for c in COST)
        both=lambda r:float(r['relative'])>EPS and float(r['cm'])>float(r['refCM'])+EPS
        eq=all(both(t) and int(t['ok'])==1 for t in find('matched'))
        delayed=all(both(t) for t in find('stress')if t['case']=='single')
        omit=all(both(t) for t in find('remove') if t['case'] in ('main1','stress1')and t['phase']=='full')
        walk=all(both(t) for t in find('walk'))
        ev={c:intervention(get(c,k),get(c,b))for c in COST}
        verdict=rb.decide(wins,dsr,odds,[improved(q)for q in adj],eq,delayed,improved(k),complete=False,independent_events=ev,
                     omissions=None,walk_forward=walk,forward=None,original_limits=rank(k)[0]==18)
        emit('gates',key=k,ref=b,verdict=verdict['status'],bestMonth=omit,adj=sum(improved(q)for q in adj),neighborsN=len(adj),
             **verdict['gates'])
    for n,rows in tables.items():tab(Q/f'{n}.csv',rows)
    done(Q,selected=selected,qualified=False)
if __name__=='__main__':
    try:test()
    except Exception as e:fail(Q,e);raise
