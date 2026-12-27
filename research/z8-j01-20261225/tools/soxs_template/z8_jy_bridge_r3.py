"""JY17. Bridge the historical and native books with the same interval, clock and size."""
from .z8_jy_integrated_check import *
from .z8_jy_integrated_water_r1 import nt,source
from . import z8_jy_integration_native_r2 as native0,z8_jy_integrated_water_r1 as wat
from tools.market.jm8_v11 import write_frozen
names17=['J01','JY16','JY16D']
def loc(n):return R/('z8-jy17-'+n+'_20261227')
P17=loc('bridge-r3');B17=loc('history');A17=loc('audit');E17=loc('review')
start0=1206
scenarios=['native','proxy','v7','third','empty','single','delay','half','thin','cross5','stuck','venueHalf','lagV','withoutBNO','withoutLLY','noCatch','noV7','noThird','noCoord','noRefund','coinLag','v7Lag','thirdLag','venueFree','no3Fund','trulyNoBNO','trulyNoLLY']
def plan17():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(R16/'protocol.json')
    p.update(strategy_id='Z8.JY17-bridge',strategy_version='0.1.3',variants={k+'-'+s:'Z8.JY17-'+k+'-'+s+'@0.1.3'for k,s in product(names17,scenarios)},controls=names17,
       data_visibility=dict(source={f.name:verified(f)for f in [F,T,B,X,L,Y,YD,R16,H16,study]},script=digest(Path(__file__)),code={Path(f.__file__).name:digest(Path(f.__file__))for f in [native0,wat,d.du.settled,j.localguard,d.simulator30,nt,wood]}),
       windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
       parameters=dict(events=old.blocks,scenarios=scenarios,goal='不改信号。把全期相对收益拆成此前1206期、最后94期连续、同窗口重启、同窗口原生执行。若同窗连续已经落后，则不能把长短差归咎于成交。两种混合路径分别替换V7和第三仓，两种切换次序平均分配执行差额。三个仓的贡献按净简单损益比例映射到净对数后逐期加总。比较两个成本的正常与执行压力，禁止按结果择参。',
       clock='沿用长窗及原生历史约定。纽约共同收盘与已完成UTC20日线决策，北京08时原挂法，分钟只模拟成交。第三仓原生用六合约分段流动性代理。原始引擎按首日目标向零取整核心库存并按现金入账，第三仓空，重启记录重置，195保留可见排名。另测真正空仓，首次入场扣费。切换为V7日收益代理时其持仓使用对应目标；第三仓代理采用日线次开。延迟旧复合平移、单次平移与V7市场状态滞后分别诊断。成交按锚定价请求额加权，下一共同收盘前成交单列。无真实委托。',
       samples='非布油用正式J01冻结选中标的定义，区分只看非布油日、全程撤去布油期第三仓额外干预、各月未使用布油收益的块。替换仅在原195上关闭增强，不删除布油行情。原生回放独立账户，但与全历史重叠。首轮先冻结，单项分别关闭报价、V7变化、第三仓干预、额外协调。三者既有验证一并复核。'),
       scoring='以双成本相对同情景J01的净终值、回撤及独立覆盖评估。沿用已登记62条的PBO与DSR，不把执行压力当新策略。94期不足126期，不能视为独立前瞻。报告全部反证与真实订单覆盖缺口。')
    p['parameters']['extra']='重算选择性撤销时把让位开关对准全局序号，核查非布油真实换池与非LLY换池，独立延迟加密目标或V7目标或第三仓请求，关掉回流额、第三仓资金费或将有量第三仓报价放宽到单笔交易上限。换池时采用事前逐日评分排除对应资产，月中开账按同一规则重算并预热。'
    p['parameters']['correction']='首轮协议函数缺少返回值，作废全部首轮数据。新目录完整重跑，不调整试验规则。另检查原生与全窗相同日期的行情差异。'
    return p
@lru_cache(None)
def emptySim():
    src=inspect.getsource(d.simulator30.simulator)
    anchor='    env=dict(vars(du.settled)'
    assert src.count(anchor)==1
    src=src.replace(anchor,"""    change('qty=np.trunc(weights[0]*SEED/price/lot)*lot','qty=np.zeros_like(price)')
    change('pos=np.trunc(weights[0]*SEED/price/lot)*lot','pos=np.zeros_like(price)')
    change('if not i:carry=common*total','if not i:carry=np.zeros_like(common)')
    change('                    assert limit>0', '''                    if 0<j<4 and buy and not reduce[j] and begin==submit and abs(qty[j])<lot[j]*.5:
                        limit=improve(i,j,limit,a[begin,j,0],tick[j])
                    assert limit>0''')
"""+anchor)
    env=dict(vars(d.simulator30));exec(src,env)
    return env['simulator'](size,True)
def back17(c,k,mode):
    # Keep the archived independently opened ledger and replace one assumption at a time.
    alias=candidates.get(k,k);hybrid=mode in ['third','proxy'];synthetic=mode in ['v7','proxy']
    s=mode if mode in ['single','delay','cross5','half','stuck','thin','lagV']else 'normal'
    js=source()if k in candidates else inspect.getsource(play)
    if mode=='noCatch':js=js.replace('if coin and','if False and')
    if mode=='noV7':js=js.replace('if sector else (orig,r0)','if False else (orig,r0)')
    if mode=='noCoord':js=js.replace('if rule==2 else 0.', 'if False else 0.')
    # The native third-sleeve quote cap uses its own execution loop.
    if synthetic:
        js=js.replace("g=j.limits.patch('entry',level,late,s in ('half3','block3'))","g=d.locally(j.limits.patch('entry',level,False,False),volatility=j.inputs().sd[start0:])")
    if mode=='empty':js=js.replace('wood.custom(size,True)','emptySim()')
    # V7 daily credit in the proxy bridge, trades in the native bridge.
    tok='    axis=SimpleNamespace('
    if hybrid:js=js.replace(tok,"    ax=j.diag.clone(ax,{'vol=vol[sl];semi=None':'vol=vol[sl];semi=semi[sl]'})\n"+tok)
    js=js.replace('not on[i] and remove','not on[start0+i] and remove')
    if mode=='noRefund':
        js=js.replace('            return a\n    anchor=',"            q['refund']=0.;q['returning']=0\n            return a\n    anchor=")
        assert "q['refund']=0." in js
    if mode in ('coinLag','v7Lag'):
        sl=':4' if mode=='coinLag'else '4:'
        js=js.replace('    delta=abs(np.diff(w',f'    w[1:,{sl}]=w[:-1,{sl}].copy()\n    delta=abs(np.diff(w')
    if mode=='thirdLag':
        js=js.replace('    def instrument(f):',"    g=j.diag.clone(j.localguard.bind,{'        if late:'+chr(10):'        if True:'+chr(10)})\n    def instrument(f):")
    ds0=readp(c,'J01')['asset'];mask=ds0==('BNO'if mode=='withoutBNO'else'LLY')
    if mode=='noThird':mask[:]=True
    off=[(i,i+1)for i in np.flatnonzero(mask)if i>=start0]if k!='J01' and mode in ['withoutBNO','withoutLLY','noThird']else []
    # Supply generated historical function without mutating any imported strategy.
    src=inspect.getsource(native0.native)
    if mode in ('trulyNoBNO','trulyNoLLY'):
        src=src.replace('            self.base=Warm()',"""            z=self.base.ref.s
            score=z.score.copy();score[:,remove_idx]=0.
            self.base.ref.s=SimpleNamespace(**(vars(z)|dict(score=score)))
            for t0 in range(start0):
                self.base.decide(t0,np.zeros(len(j.names)),0.)""")
    src=src.replace("src=inspect.getsource(play).split","src=js.split")
    src=src.replace("env=dict(vars(nt),origin_i=start,", "env=dict(vars(nt),allowed=allowed,origin_i=start,")
    src=src.replace('if limited and qty','if allowed[i] and limited and qty')
    src=src.replace("sig=volatility[origin_i+i,", "sig=volatility[origin_i+max(0,i-int(isLate)),")
    src=src.replace("px>d.cl[i,j]*","px>d.cl[max(0,i-int(isLate)),j]*")
    src=src.replace("allowed=allowed,origin_i=", "allowed=allowed,isLate=late0,origin_i=")
    src=src.replace("base,fees=env['exec_fn']('liquid')","base,fees=env['exec_fn']('thin'if mode0=='venueHalf'else ('nofund'if mode0=='no3Fund'else 'liquid'))")
    src=src.replace("nt.ctx[c],venue,size)","nt.ctx[c],None if synthetic else venue,size)")
    src=src.replace("src=src.replace('t=max(0,i-int(late))','t=i')","src=src.replace('t=max(0,i-int(late))','t=max(0,i-int(late))')")
    src=src.replace("env['play'](c,k)","env['play'](c,k,s=case0,off=off0,remove='T')")
    if mode=='venueFree':
        src=src.replace("exec(compile(src,'<native entry>'","src=src.replace('        offered=known[:,:,2]', '        qtycap[qtycap>0]=1.e12\\n        offered=known[:,:,2]')\n    exec(compile(src,'<native entry>'")
    allowed=np.ones(94,bool)
    for lo,hi in off:allowed[lo-start0:hi-start0]=False
    env=dict(vars(native0),js=js,remove_idx=3 if mode=='trulyNoBNO'else 0,synthetic=synthetic,mode0=mode,off0=off,case0=s,allowed=allowed,late0=s in ('delay','single')or mode=='thirdLag',emptySim=emptySim)
    exec(compile(src,'<JY17>','exec'),env)
    return env['native'](c,alias)
def orig17(c,k):
    if k=='J01':return named(L,c+'-J01.npz')
    return named(Y if k=='JY16'else YD,f'{c}-{k}-native.npz')
def stats17(a,r,c,k,s,trig):
    end=np.array([v[3]for v in nt.tape[2]])
    raw=a['raw'];nav=a['nav'];cal=a['calendar']
    np.testing.assert_allclose(np.diff(nav)/nav[:-1],raw.sum(1)/size,atol=1.e-9)
    early=np.zeros(len(a['requests']));fills=np.zeros_like(early)
    for oid,j0,at,px,qty in a['fills']:
        i=a['requests'][oid][0];fills[oid]+=abs(qty)
        if at<end[i]:early[oid]+=abs(qty)
    amounts=np.zeros((94,2,2,5));orders=[]
    for oid,o in enumerate(a['requests']):
        i,day,j0,buy,red,flat,qty,anchor,filled,notional,left=o[:11]
        assert abs(fills[oid]-filled)*anchor<1.e-5
        cash=[abs(qty)*anchor,early[oid]*anchor,filled*anchor,notional,abs(qty)*anchor-filled*anchor]
        amounts[i,int(j0>=4),int(red)]+=cash
        orders.append(dict(cost=c,key=k,case=s,day=day,decision=nt.dates[i],asset=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY'][j0],reduce=red,flat=flat,requested=cash[0],timely=cash[1],filled=cash[2],notional=notional,left=cash[4]))
    nums='reserve prior budget goal actual_usd confirmed turn fee resize paid slip request matched over under growth rotation filled short pushed refund cratio vratio'.split()
    mat=np.array([[v.get(t,0.)for t in nums]for v in r])
    assert np.all(mat[:,0]+1.e-9>=mat[:,1])
    allq=amounts.sum((0,2))
    book=dict(nav=nav,cal=cal,raw=raw,orders=amounts,t=mat,trigger=trig[:94],fees=np.array([[w[9],w[10]]for w in a['ledger']]),assets=np.array([t['winner']for t in r]),goals=a['chosen'],coin=a['coinp'])
    if s=='native':
        q=orig17(c,k)
        for f in ['nav','cal']:np.testing.assert_allclose(q[f],book[f],atol=1.e-7,rtol=1.e-10)
    return book,orders,nums
def run():
    P17.mkdir(exist_ok=True);p=plan17();assert p and p['strategy_id'];freeze(P17,p);assert read_json(P17/'protocol.json')['strategy_id']==p['strategy_id'];print('sealed',flush=True)
    nt.prepare_native();boot();ix=[];orders=[];opening=[]
    tape=nt.tape;full=d.du.market;offset=(int(tape[-1])-int(full[-1]))//60000
    print('tapes',offset,tape[0].shape,full[0].shape,tape[2][0],full[2][1206],flush=True)
    test=[]
    for n in range(94):
        a=tape[2][n];b=full[2][n+1206];u=a[0];v=a[3];s0=b[0];s1=b[3]
        e=tape[0][u:v,:4,:];f=full[0][s0:s1,:4,:]
        test.append(dict(n=n,start=nt.dates[n],bars=v-u,fullbars=s1-s0,same=int(np.array_equal(e,f,equal_nan=True)),opening=int(np.array_equal(e[0,:,0],f[0,:,0],equal_nan=True)),close=int(np.array_equal(e[-1,:,3],f[-1,:,3],equal_nan=True)),sameFunding=int(np.array_equal(tape[1][u:v,:4],full[1][s0:s1,:4],equal_nan=True))))
    rowsave(P17,'tape.csv',test)
    for s in scenarios[-9:]+scenarios[:-9]:
        for c,k in product(cost,names17):
            if k=='J01'and s in ['noV7','noThird','withoutBNO','withoutLLY','noCoord','noCatch','lagV','noRefund']:continue
            a,r,flags=back17(c,k,s)
            x,order,nums=stats17(a,r,c,k,s,flags)
            if s in ['native','empty']:
                px=nt.tape[0][0,:,0];lot=nt.tape[4]
                initial=np.trunc(d.du.control[c]['dyn25'][1206]*size/px/lot)*lot if s=='native'else np.zeros(7)
                assert np.allclose(initial,[a['ledger'][0][5][q]-sum(u for oid,j0,at,pr,u in a['fills']if at<a['ledger'][0][1] and j0==q)for q in range(7)],atol=1e-5)
                opening.append(dict(key=k,cost=c,case=s,**dict(zip(['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY'],initial*px))))
            f=f'{s}-{k}-{c}.npz';store(P17/f,**x);orders.extend(order);ix.append(dict(key=k,cost=c,case=s,file=f))
        print(s,flush=True)
    for name,tab in [('index',ix),('orders',orders),('opening',opening)]:rowsave(P17,name+'.csv',tab)
    finish(P17,dict(paths=len(ix),trace=nums,forward=0,orders=False));print(verified(P17))
if __name__=='__main__':run()
