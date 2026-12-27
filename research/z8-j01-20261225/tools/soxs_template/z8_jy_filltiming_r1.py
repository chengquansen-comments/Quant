"""JY21. Sensitivity to order volume, minute boundary and fill priority. No account data."""
from .z8_jy_withdraw import *
B21=loc('timing-r1')
hyp=['original','early','earlyCrypto','earlyV7','touch','fullTouch','earlyFull','extraVolume']
@lru_cache(None)
def sim(mode):
    src=inspect.getsource(d.simulator30.simulator)
    anchor='    env=dict(vars(du.settled)'
    assert src.count(anchor)==1
    edits="""    change('                    assert limit>0', '''                    if 0<j<4 and buy and not reduce[j] and begin==submit and abs(qty[j])<lot[j]*.5:
                        limit=improve(i,j,limit,a[begin,j,0],tick[j])
                    assert limit>0''')
"""
    if mode.startswith('early'):
        offset={'earlyCrypto':'int(j>=4)','earlyV7':'int(j<4)'}.get(mode,'0')
        edits+=f"""    change('bars=a[begin+1:end-1,j]','bars=a[begin+{offset}:end-1,j]')
    change('begin+2+int(h)','begin+1+{offset}+int(h)')
"""
    if mode in ['touch','fullTouch','earlyFull']:
        edits+="""    change('bars[:,1]<limit*(1-hurdle)','bars[:,1]<=limit*(1-hurdle)')
    change('bars[:,2]>limit*(1+hurdle)','bars[:,2]>=limit*(1+hurdle)')
"""
    if mode in ['fullTouch','earlyFull']:
        edits+="""    change('for h in np.flatnonzero(vol*participation>=lot[j]):','''for h in np.flatnonzero(vol>0):''')
    change('amount=min(remain,np.floor(vol[h]*participation/lot[j])*lot[j])','amount=remain')
"""
    if mode=='extraVolume':edits+="    change('    journal=[];orders=[];', '    participation*=2.;journal=[];orders=[];')\n"
    src=src.replace(anchor,edits+anchor)
    env=dict(vars(d.simulator30));exec(src,env)
    return env['simulator'](size,True)
def run():
    B21.mkdir(exist_ok=True);p=read_json(P17/'protocol.json')
    p.update(strategy_id='Z8.JY21-fill',strategy_version='0.1.1',variants={k+'-'+s:'Z8.JY21-'+k+'-'+s+'@0.1.1'for s in hyp for k in names17},data_visibility=dict(parent=verified(D20),script=digest(Path(__file__))))
    p['parameters'].update(extra='事后压力边界，不按实单择参。共同收盘、08时报价和到期不变。原规则排除每个阶段首尾分钟；early允许已知开盘价后同一分钟成交，入账不早于分钟末，分加密与V7。touch允许触价；fullTouch假定首次触价且有对手量就可全成；earlyFull合并；extraVolume双倍参与。第三仓保持原生逐段。正常与单移分别与相同情景J01比，不能据此认定真实收益。')
    freeze(B21,p);print('sealed',flush=True);nt.prepare_native();boot()
    rows=[]
    for mode in hyp:
        def policy():return source().replace('wood.custom(size,True)','special')
        code=inspect.getsource(back17)
        code=code.replace("    src=inspect.getsource(native0.native)","    js=js.replace('wood.custom(size,True)','special')\n    src=inspect.getsource(native0.native)").replace('js=js,remove_idx=','js=js,special=special,remove_idx=')
        env=dict(globals(),special=sim(mode));exec(compile(code,'<JY21 fill>','exec'),env)
        for s,c in product(['native','single'],cost):
            for k in names17:
                a,t,g=env['back17'](c,k,s);z,_,_=stats17(a,t,c,k,mode+'-'+s,g)
                if mode=='original':np.testing.assert_allclose(readshort(c,k,s)['nav'],z['nav'],rtol=1.e-9)
                if k=='J01':b=z
                name=f'{mode}-{s}-{k}-{c}.npz';store(B21/name,**z)
                v=z['orders'].sum((0,2))
                rows.append(dict(mode=mode,case=s,key=k,cost=c,file=name,fillC=v[0,1]/v[0,0],fillV=v[1,1]/v[1,0],dd=dd(z['cal']),**attr(z,b,np.arange(94))))
        print(mode,flush=True)
    rowsave(B21,'results.csv',rows);finish(B21,dict(paths=len(rows),forward=0,orders=False));print(verified(B21))
if __name__=='__main__':run()
