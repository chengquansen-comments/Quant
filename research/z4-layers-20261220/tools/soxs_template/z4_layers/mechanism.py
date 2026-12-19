"""Post-primary mechanism checks. New counterfactuals, no production selection."""
from simulate import *
from types import FunctionType
SUP=ROOT/'z4-mechanism_20261220'
MK=['VB','VR','QB','QR','QC','QS','QCS','QALL','FALL']
def special(c,ds,b):
    book,_=allocations(c,ds,b)
    out={'O0':book['O0'],'QALL':book['HRP'],'FALL':book['FAC']}
    for prefix,k in [('V','I7'),('Q','HRP')]:
        e=book['E'];a=book[k]
        total=e[:,:4].sum(1)
        new=a[:,:4]* (total/a[:,:4].sum(1))[:,None]
        for suffix,btc,others in [('B',new[:,0],e[:,1:4]),('R',e[:,0],new[:,1:4])]:
            v=e.copy();v[:,0]=btc;v[:,1:4]=others*((total-btc)/others.sum(1))[:,None]
            np.testing.assert_allclose(v[:,:4].sum(1),total,atol=1e-12)
            out[prefix+suffix]=v
        if prefix=='Q':
            v=e.copy();v[:,:4]=new;out['QC']=v
            y=e.copy();y[:,4:]=a[:,4:]*(e[:,4:].sum(1)/a[:,4:].sum(1))[:,None]
            out['QS']=y;out['QCS']=np.column_stack([new,y[:,4:]])
    return out,{}
def run():
    proto=read_json(PATH/'protocol.json')
    proto.update(strategy_id='Z4-M',baseline='Z4-L-E@0.1.0',
        scoring='读取主成本分解后追加，仅定位BTC份额与其余币种相对配置，不用于筛选。VB/VR沿用倒波，QB/QR沿用HRP。B只移动BTC份额，R只移动其余币种相对权重；QC、QS、QCS分别单独改变加密、V7、两者类内权重。QALL、FALL使用各自新敞口居中趋势，对照主研究HRP、FAC因前缀匹配沿用原币种趋势中心的结果。统一补计累计PBO和DSR。')
    proto['parameters'].update(ids={k:'Z4-M-'+k+V for k in MK},family=KEYS[1:]+MK)
    proto['data_visibility'].update(primary=digest(PATH/'protocol.json'),code=digest(Path(__file__)))
    freeze(SUP,proto)
    make=FunctionType(plans.__code__,plans.__globals__|dict(PATH=SUP,allocations=special,KEYS=['O0']+MK,RESEARCH=MK))
    ds,args=d.prepare();_,dates,data=tape.load(ds);assert dates==ds
    sl,nd,native=engine.calendar('native',dict(dates=ds))
    for c in COST:
        table,detail=make(c,args[c],ds);ref=np.array(unpack(STUDY,c+'-A0')['path']['nav'])
        for k in MK:
            w,v,late=table[k];q=simulation(data,ds,table[k],c,ref,True)
            st,l=execute(data,ds,table[k],c,'delay')
            q['delay']=dict(metrics=stats(ds,l),path=l,execution=st)
            st,l=execute(native,nd,(w[sl],None,None),c,native=True,risk=True)
            q['native']=dict(metrics=stats(nd,l),path=l,execution=st)
            pack(SUP,c+'-'+k,q)
            print(c,k,round(q['metrics']['cagr'],4),round(q['metrics']['calmar'],3),flush=True)
if __name__=='__main__':run()
