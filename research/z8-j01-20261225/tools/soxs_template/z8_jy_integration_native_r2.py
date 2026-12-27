"""Independent 94 common-close native overlap. Frozen signals with an empty initial account."""
from .z8_jy_integration_stress import *
from . import z8_wxc10_native as nw
nt=d.nt
L=root('native-r2')
def native(c,k):
    start=d.du.dates.index(nt.dates[0]);assert start==1206
    # Keep initial limits active at every permitted native offer. No fill at a worse price.
    src=inspect.getsource(nt.exec_fn);token='                amt=np.floor(min(remaining[j]'
    assert src.count(token)==1
    src=src.replace(token,"""                if limited and qty[j]<=1.e-10:
                    sig=volatility[origin_i+i,lookup[assets[j]]]
                    if not np.isfinite(sig) or px>d.cl[i,j]*np.exp(.5*sig):continue
"""+token)
    env=dict(vars(nt),origin_i=start,limited=grid[k][0]=='X109',volatility=j.inputs().sd,lookup={n:i for i,n in enumerate(j.names)})
    exec(compile(src,'<native entry>','exec'),env)
    base,fees=env['exec_fn']('liquid');fees[0]=nt.ctx[c].fee
    def venue(i,eq,universe,cl,op,q,wanted,deploy):
        u,pl,amt,expo,extra=base(i,eq,universe,cl,op,q,wanted,deploy)
        return u,{s:pl.get(s,0.)for s in universe},amt,expo,extra
    p=j.inputs()
    for idx,name in enumerate(j.names[6:],6):
        nt.ctx[c].cl[name]=np.nan_to_num(p.px[start:,idx],nan=1.)
        nt.ctx[c].op[name]=np.nan_to_num(p.op[start:,idx],nan=1.)
    config=(nt.sl,nt.dates,nt.tape,nt.ctx[c],venue,size)
    family=j.src53.family.engine
    family=j.diag.clone(family,{'else \'normal\',alt=alt)':"else 'normal',native=native_cfg,alt=alt)"})
    family=d.locally(family,native_cfg=config)
    src=inspect.getsource(play).split('    x=quote.observe')[0]
    src=src.replace('d.locally(j.src53.family.engine,m=axis)','d.locally(family,m=axis)')
    src=src.replace("        g=j.limits.patch('entry',level,late,s in ('half3','block3'))","        g=j.localguard.bind")
    src=src.replace('    class Policy(j.first96.Rule):',"""    class Warm:
        def decide(self,t,old,cap):
            feat=du.books[c][j.m.vote][1][t]
            ix,cut,prev,amt,_,_,_,pause,hot=feat[3]
            idx=ix-int(ix>3)
            self.info=dict(winner=j.names[idx]if idx>=0 else 'CASH',cut=cut,pause=pause,hot=hot)
            return np.array(j.localguard.goals(list(old[:6]),cap,.5,feat)+[0.]*(len(old)-6))
    class Policy(j.first96.Rule):
        def __init__(self,*a):
            super().__init__(*a)
            self.base=Warm()""")
    src=src.replace('a=super().decide(i,','a=super().decide(start0+i,')
    src=src.replace('t=max(0,i-int(late))','t=i')
    src=src.replace('raw,px,info=wood.input0(c);','raw,px,info=wood.input0(c);px=px[start0:];info=wood.rules.state(raw[start0:,1:4],px);')
    src=src.replace('j.src53.instrument(f)','markfn(f)')
    src+='    return y,trig\n'
    markfn=d.locally(j.src53.instrument,features53=lambda:dict(mark=j.src53.features53()['mark'][start:]))
    env=dict(globals(),start0=start,family=family,markfn=markfn)
    exec(compile(src,'<native bundle>','exec'),env)
    (a,tr),trig=env['play'](c,k)
    assert len(a['nav'])==95
    return a,tr,trig
def run():
    L.mkdir(exist_ok=True);p=read_json(F/'protocol.json')
    p.update(strategy_id='Z8.JY13-native',strategy_version='0.1.3',windows=['2026-07-29','2026-12-10'],data_visibility=dict(parent=verified(F),native=verified(nw.N),script=digest(Path(__file__))))
    p['parameters'].update(native='追加反证。94期，独立空仓7.5万固定执行，目标和保护沿用冻结上游。七腿原生行情及第三仓六标的成交代理，价格、资金费和容量按原档，第三仓新开限价用当日收盘预设上限逐次限制原生报价。原195排名及趋势按已冻结逐日信号，订单、仓位和重启年龄从零开始，J01、C及SV12逐日核对独立原生归档。样本与长窗重叠。')
    freeze(L,p);print('sealed',flush=True);nt.prepare_native();boot()
    base=np.load(nw.N/'paths.npz')['nav'];idx=data(nw.N,'native')
    rows=[]
    for c in cost:
        for k in ['J01','C','V','X93','X109','JY13','JY15','JY15R','X93+C+V']:
            a,tr,flag=native(c,k);v=a['nav'];cal=a['calendar']
            if k in ['J01','C']:
                i=next(i for i,r in enumerate(idx)if r['key']==('J'if k=='J01'else 'catch')and r['cost']==c)
                np.testing.assert_allclose(v,base[i],rtol=1.e-8)
            if k=='V':
                i=next(t['i']for t in read_json(combo/'index.json')if t['key']==svid and t['case']=='native'and t['cost']==c)
                np.testing.assert_allclose(v,np.load(combo/'paths.npz')[str(i)+'_nav'],rtol=1.e-8)
            if k=='J01':b=v
            store(L/f'{c}-{k}.npz',nav=v,cal=cal)
            rows.append(dict(cost=c,key=k,total=v[-1]/v[0]-1,relative=v[-1]/b[-1]-1,dd=max(1-cal/np.maximum.accumulate(cal)),trigger=flag.sum()))
            print(c,k,rows[-1],flush=True)
    rowsave(L,'metrics.csv',rows);finish(L,dict(paths=len(rows),orders=False,forward=0));print(verified(L))
if __name__=='__main__':run()
