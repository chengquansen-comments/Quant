"""MS37. Verify the causal portability of the cash rule without reselecting either sleeve."""
from .z8_msr_check import *
F=H/'05-extra'
sets=['A','B','C','E03']
def replay(c,label,rule):
    method='14'if label in ('A','B')else'price'
    crypto='01'if label in ('A','C')else'02'
    def monthly(_,ex):
        assert not ex
        if label=='E03':
            return np.where([d[:7]=='2022-01' for d in rt.ds],eng.monthly('14'),eng.monthly('price'))
        return eng.monthly(method)
    ep=m.d.locally(early,eng=NS(early_bank=lambda c,v,t,w:eng.early_bank(c,v,method,w)))
    adapt=m.d.locally(engine,eng=NS(monthly=monthly,leg=eng.leg,inp=eng.inp),caps=lambda c,scale:book.vectors(c,crypto)[:2])
    x,_,_=m.d.locally(late,engine=adapt)(c,rule)
    return eng.join(x,ep(c,rule))
def paired(c):
    eng.boot()
    rows=[]
    for label in sets:
        y=old.get(c,label)if label!='E03'else eng.load(old.P/f'{c}-E03.npz')
        neutral=replay(c,label,Rule())
        for n in y:np.testing.assert_array_equal(y[n],neutral[n],err_msg=label+n)
        x=replay(c,label,spec['29'])
        h.store(F/f'{c}-{label}.npz',**x)
        for ph in ['full','pre','post']:
            l,r=spans[ph]
            rows.append(dict(cost=c,parent=label,vsMS02=compare(x,get(c,'D'),ph)['relative'],vsMS01=compare(x,get(c,'A'),ph)['relative'],**compare(x,y,ph)))
        print(c,label,flush=True)
    tab(F/f'paired-{c}.csv',rows)
def run():
    validate(P)
    lock(F,'37-paired',[P,old.P,ms.P,h.J],dict(scope='事后可迁移性诊断，不择优。MS29完全沿用三期退现金并少加。逐一套用另外三个原始交叉组合 A=MS01、B=14期取样与倾斜、C=105期涨幅与原配置，另在MS02仅替换2022年1月选标为14期取样。各自中性路径须先全字段相等。',rule=asdict(spec['29'])),{k:'Z8.MS37-'+k+'@0.1.0'for k in sets})
    for c in COST:paired(c)
    done(F,neutral=8)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(F,e);raise
