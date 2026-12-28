"""Restore the predeclared pure-age sensitivity controls at the exact JLR96 pressure line."""
from .z8_jlf_checks import *
repair=path6('ages-r1')
keys6=['JLS61-10','JLS61-14']
def withage():
    txt=only(inspect.getsource(replay6),"            elif m=='constant':","            elif m=='ageModel':v=severity*clock(age)\n            elif m=='constant':")
    ns=dict(globals());exec(compile(txt,'<age denominator>','exec'),ns);return ns['replay6']
agefn=withage()
def play6(c,a,s='normal',scale=None,off=()):
    if a['signal']=='age'and a['h']!=12:
        return agefn(c,a|dict(signal='ageModel'),s,scale,off)
    return replay6(c,a,s,scale,off)
def src6(k):return repair if k in keys6 else index6(k)
def view6(c,k,s='normal'):
    if k in keys6 and s=='normal':return dict(np.load(repair/f'normal-{c}-{k}.npz'))
    return read6(c,k,s)
solve_ver=d.locally(solve6,replay6=play6)
selected=d.locally(selection,read6=view6)
rert=d.locally(check,read6=view6,solve6=solve_ver,index6=src6)
omit6=d.locally(withdraw,read6=view6,replay6=play6,index6=src6)
def fix():
    lock6(repair,'ages-r1',{k:models[k]for k in keys6},dict(reason='首轮原年龄对照的h只传给了新时钟，旧连续均龄默认仍为12期。原始文件保留并按实际重复路径列为无效。只补预设10和14，沿用JLR96的95%限额。修正后必须与历史引擎只改h的整条账本一致。'),[D5,attr])
    boot();out=[]
    for k in keys6:
        for c in cost:
            z=play6(c,models[k]);y=settled(c,change(netset[parent],age=models[k]['h']))
            for n in ['nav','cal','book','limits','goal','decision']:np.testing.assert_allclose(z[n],y[n],atol=1.e-7,rtol=1.e-10)
            assert not np.allclose(z['nav'],ledger(c,parent)['nav'])
            out.append(saveone(repair,k,c,'normal',z))
    rowsave(repair,'index.csv',out);finish(repair,dict(orders=False,forward=0));print(verified(repair))
if __name__=='__main__':
    if sys.argv[1]=='repair':
        try:fix()
        except Exception as e:record_failure(repair,e);raise
    else:
        print(selected(),flush=True)
        for name in selected()[3:]:rert(name);omit6(name)

