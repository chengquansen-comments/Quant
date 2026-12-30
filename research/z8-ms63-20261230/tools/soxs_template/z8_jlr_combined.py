"""JLR joint ledger. The pre-existing modules are imported, never mutated."""
from .z8_jlr_core import *
from . import z8_jpl_native as orig_native
from unittest.mock import patch
F=outp('permission-r2');VE=outp('proxy');FIRST=outp('main');SECOND=outp('other')
# crypto state, industry, redeployment, extra weighting, WXC, crypto age, V7 line
def spec(c='link',v='confirm',t='sweep',votes=False,chase=False,age=12,limit=.90):
    return (c,v,t,votes,chase,age,limit)
primary={
'JLR01':spec(),
'JLR02':spec('link','rebound'),
'JLR03':spec('link','cycle'),
'JLR04':spec('link','proxy'),
'JLR05':spec('link','simple',votes=True),
'JLR06':spec('risk','confirm','park'),
'JLR07':spec('simple','confirm','sweep',True),
'JLR08':spec('price','slope'),
'JLR09':spec('div','light'),
'JLR10':spec('link','confirm','park',False,True),
'JLR11':spec('link','simple','push'),
'JLR12':spec('tail','simple','park')}
neighbor={'JLR01-Z15':spec('fast'),'JLR01-Z25':spec('slow'),'JLR01-D10':spec(v='lo'),'JLR01-D20':spec(v='hi'),
          'JLR01-C1':spec('pulse'),'JLR01-C5':spec('five'),'JLR01-V1':spec(v='early'),'JLR01-V3':spec(v='slow')}
controls0={'JLR00':spec('simpleM','trim','full',True,True),'JLR-C':spec('link','trim','full',True,True),
    'JLR-V':spec('simpleM','confirm','full',True,True),'JLR-T':spec('simpleM','trim','sweep',True,True),
    'JLR-R':spec('simpleM','trim','full',False,False),'JLR-CV':spec('link','confirm','full',True,True),
    'JLR-CT':spec('link','trim','sweep',True,True),'JLR-VT':spec('simpleM','confirm','sweep',True,True)}
all0=primary|neighbor|controls0
grids=[{k:all0[k]for k in ['JLR00',*list(primary)[:6],*list(neighbor)[:4],'JLR-C','JLR-V','JLR-T']},
       {k:all0[k]for k in [*list(primary)[6:],*list(neighbor)[4:],'JLR-R','JLR-CV','JLR-CT','JLR-VT']}]
def cost_count(p):
    cr,se,th,vt,catch,h,limit=p
    # Frozen JPL functional groups. Charge both an independent action and any new conditions.
    nc,sc=(8,11)if cr=='simpleM'else (5-int(cr=='simple')+int(cr=='tail')+int(cr in ('tail','risk')),8-int(cr in ('price','simple'))-2*int(cr=='div')+int(cr in ('risk','tail','clear'))+2*int(cr=='tail'))
    nv,sv=(13,22)if se=='trim'else(10-int(se=='bare'),16-int(se in ('bare','simple'))+int(se in ('cycle','rebound','slope','stay')))
    nt0,st={'full':(12,24),'park':(1,2),'sweep':(2,3),'push':(3,5)}[th]
    a=[nc,nv,nt0,3+int(vt)+int(catch)]
    b=[sc,sv,st,5+int(vt)+2*int(catch)]
    return dict(groups=sum(a),signals=sum(b),layers='|'.join(map(str,a)),items='|'.join(map(str,b)),inside=int(sum(a)<=20 and sum(b)<=35))
note=dict(order='正常档、V7、第三仓、投票、追价、仓龄中心、V7限制',family=all0,
   thesis='以JPL37分模块重建再合并。加密共用状态表，行业深跌修复分步建立，第三仓只按原195正分月度最强定额，已无交易资格的闲置预留可回收。风险按同一账户冲击损失、分档和未成交库存计量。若前后段不一致或减半靠提高敞口、风险超线、放弃趋势则拒绝。',
   counting='严格继承40组71项。加密组为突破、持有、共同冷却、共同止险、可选BTC轮换，分支即时退出和影子尾损另加。V7五组短侧保留模型与基础恢复，方向顶部、深跌进攻、弱势恢复、泡沫和外层各一组。即使删掉相对弱势仍计斜率组。资金保留两核心均龄、目标压力和统一逐笔审批，投票与追价另计。未把共同上游计入分母。',counts={k:cost_count(x) for k,x in all0.items()},
   timing='四长历史资产，SPCX/ANT无合格历史且稀少，不参与精简版。park不提前退闲置。sweep无条件退未承诺的闲置保留2.5点。push增加浮盈留存与按入场额定一半额度递增，首次及每次最多2.5点。第三仓现金取决于实际卖出，原X109首买价限仅完整第三仓保留。两核原增强15%平分或保留投票。冷却版关WXC，保留345。',fields='共用1.3倍严重冲击与第三仓45%损失；80%限第三仓与加密新增，90%拦可退V7新增，已持取严，不提前抵销卖单。审批风险不保证真实强平安全。新增工具许可用原Z3当期前的状态算，不臆填原空白；已有系数原样保留。')
@lru_cache(None)
def industry(c,k):
    if k=='trim':return sector(c,k)
    f0=V/f'{c}-{k}.npz'
    if not f0.exists():f0=VE/f0.name
    with np.load(f0)as f:x=f['x'];e=f['e']
    with np.load(linked/'paths.npz')as z:w=z[c+'raw'];share=z[c+'share'];g=z[c+'ratio']
    table={(q['day'],q['clock']=='open'):float(q['target'])for q in data(linked,'clock') if q['cost']==c}
    gap=np.r_[0,x[1:,3]*x[:-1,7]/x[1:,7]*(1-x[1:,5]/x[1:,1])]
    nav=[];pos=[];qty=1.;money0=0.
    for i,day in enumerate(d34):
        for op in (True,False):
            if (day,op)in table:
                px=x[i,int(op)];u,money0,_,_=fund(qty*px,money0,table[day,op],gap[i] if op else x[i,2],d.du.u.COST[c]);qty=u/px
        eq=qty*x[i,0]+money0;nav.append(eq);pos.append(e[i]*qty*x[i,0]/eq)
    current=np.array(pos)*share[:,None]*1.05
    with np.load(F/f'{c}.npz')as z:
        need=(abs(z['reference'])<1.e-11)&(abs(e)>1.e-10)
        # Z3.advance's current signed-quantity step, using only prior state.
        proposed=current*z['allow'];prev=z['prior']
        keep=np.where(proposed*prev>0,np.sign(proposed)*np.minimum(abs(proposed),abs(prev)),0.)
        gnew=keep+z['pace'][:,None]*(proposed-keep)
        w[:,4:]=np.where(need,gnew,current*g)
        assert np.max(abs(w[:,4:])-abs(current))<=1.e-9
    return w,np.diff(nav)/nav[:-1]*share[:-1]*1.05
@lru_cache(None)
def crypto(c,k):
    if k=='simpleM':return coins(c,k)
    return np.load(C/f'{c}-{k}.npz')['w']
def route(c,p,s='normal',scale=None):
    cr,se,th,vt,ch,h,limit=p
    def c0(cost0,k):return crypto(cost0,k)
    def v0(cost0,k):return industry(cost0,k)
    class Risk(Valve):
        def __init__(self,*a):
            super().__init__(*a)
            self.spec=self.spec|dict(line=limit)
        def third(self,old,tgt,q,cap):
            if th=='full':return super().third(old,tgt,q,cap)
            # Post sale, only confirmed idle principal may be reused.
            a=np.array(old);x=np.array(tgt)
            booked=abs(a).sum()
            peak=guard.stack(self.pos,self.common*(1-booked))+self.pending
            free=max(0.,(.80-stress34(peak))/coeff34-booked)
            carry=np.minimum(a,x);extra=x-carry
            return carry+extra*min(1.,free/max(sum(extra),1.e-12))
    # Warm-start native decisions on the original calendar. Remove the legacy
    # independent entry-price filter when the registered trial removed it.
    orig=inspect.getsource
    def code(fn):
        text=orig(fn)
        if fn is local.nt0.native and th!='full':
            text=only(text,"limited=grid[k][0]=='X109'","limited=False")
        return text
    fn=d.locally(layer,sector=v0,coins=c0,Valve=Risk)
    args=(cr,se,'full' if th=='full' else 'park' if th=='park'else 'four',ch,h,vt,int(th=='full'))
    if th=='push':
        cap=[]
        def capture(s1,*args,**kw):
            cap.append(s1);return compile(s1,*args,**kw)
        d.locally(compile_slim,compile=capture)()
        txt=only(cap[0],"leverage=1.5 if third in ('lever','parkBoost','fire','winner','spark')else 1.",'leverage=1.5')
        txt=only(txt,'                    if idx>=4:',"""                    if old[idx]>0. and profits[idx]>0.:
                        v[idx]=min(ceiling,max(v[idx],old[idx],min(1.5*v[idx],old[idx]+.025)))
                    if idx>=4:""")
        env=dict(fn.__globals__);exec(compile(txt,'<JLR capital>','exec'),env);fn=env['simulate']
    with patch.object(inspect,'getsource',code):
        return fn(c,args,s,scale)
def campaign(ix):
    f=[FIRST,SECOND][ix]
    freeze0(f,'combined-'+str(ix),all0,note,[V,VE,C,F])
    boot();index=[]
    for k,z in grids[ix].items():
        for c in cost:
            x=route(c,z)
            if k=='JLR00':
                r=load0(anchor,c)
                for n in ['book','nav','goal','limits','decision']:np.testing.assert_allclose(r[n],x[n],atol=1e-7,rtol=1e-10)
            fname=f'{c}-{k}.npz';store(f/fname,**x)
            index.append(dict(key=k,cost=c,file=fname))
            print(k,c,round((x['nav'][-1]/size)**(365.25/1891)-1,4),round(max(1-x['cal']/np.maximum.accumulate(x['cal'])),5),sum(x['limits'][:,4]>=1),flush=True)
    rowsave(f,'index.csv',index);finish(f,dict(orders=False,forward=0));print(verified(f))
if __name__=='__main__':campaign(int(sys.argv[1]))

