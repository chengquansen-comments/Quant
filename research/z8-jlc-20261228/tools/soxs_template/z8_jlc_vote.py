"""One more component deletion: fixed equal split of the original 15% enhancement."""
from .z8_jlc_review import *
Y7=path7('vote')
simple7={'JLC50':'JLC24','JLC51':'JLC38','JLC52':'JLC39','JLC53':'JLC41','JLC54':'JLC40','JLC55':'JLC42'}
def shape(k):
    z=units7(all7[simple7[k]]) if k in simple7 else units7(all7[k])
    if k in simple7:
        z['signals']-=1;z['groups']-=1
        for name in ['layers','items']:
            a=list(map(int,z[name].split('|')));a[-1]-=1;z[name]='|'.join(map(str,a))
    return z
def flat(k,c,s='normal',scale=None,omit=(),custom=None):
    a=all7[simple7[k]]
    getter=inspect.getsource
    def equal(fn):
        src=getter(fn)
        if fn.__name__=='budget_bind' and "if p['vote']:"in src:
            src=only(src,"if p['vote']:",f"if not any(l<=i<h for l,h in {omit!r}):frac=.5\n                elif p['vote']:")
        return src
    if a[1]=='merge'and custom is None:custom=merge5.leg5(c,'merge')
    with patch.object(inspect,'getsource',equal):return play7(c,a,s,scale,omit,custom)
def run():
    locked={k:dict(from_id=key,spec=all7[key],vote=False,counts=shape(k))for k,key in simple7.items()}
    seal7(Y7,'vote',locked,dict(note='看到38与39后追加。检查第三仓按本金定量后，是否还需要351投票。只改增强请求为等分，基准重现采用JLS17。额外试验不改验收门槛。',test='若主动双成本Calmar均提高，且达到18组30项，从中按较低Calmar最高者追加等敞口、撤回和执行复核。'),[*batch,S7,C7,V7,P7,merge5.W,prev6.auditdir])
    boot()
    ref=lab5.prior33 if hasattr(lab5,'prior33')else lab5.lab4.prior33
    # Compare the identical equal-vote-only treatment to its earlier independent archive.
    for c in cost:
        getter=inspect.getsource
        def equal(fn):
            txt=getter(fn)
            if fn.__name__=='budget_bind'and "if p['vote']:"in txt:
                txt=only(txt,"if p['vote']:", "if True:frac=.5\n                elif p['vote']:")
            return txt
        with patch.object(inspect,'getsource',equal):x=play7(c,exact)
        y=ref.look(c,'JLS17')
        for col in ['nav','book','goal','cal','limits','decision']:np.testing.assert_allclose(x[col],y[col],rtol=1e-10,atol=1.e-7)
    rows=[]
    for k in simple7:
        for c in cost:rows.append(saveone(Y7,k,c,'normal',flat(k,c)))
    rowsave(Y7,'index.csv',rows);finish(Y7,dict(orders=False,forward=0));print(verified(Y7))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(Y7,e);raise

