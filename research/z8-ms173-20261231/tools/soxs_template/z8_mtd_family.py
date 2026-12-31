"""Reconstruct cumulative prior panels by calling the registered cohort builders."""
from .z8_mtd_proof import *
panel=home/'07-family'
def panels():
    found={}
    fn=z.rb.audit.pbo
    def intercept(x,n,labels):
        shape=x['main'].shape
        if n==8 and shape[0]==N and shape[1]>=120:
            found[shape[1]]=(list(labels),x)
        return fn(x,n,labels)
    extra=[*z.all36,*[q+s for q in ['39S','40E']for s in ['L','U']]]
    vals={(c,k):z.ref36(c,k)if k in z.all36 or k=='31' else z.loadp(z.drill40,c,k) for c in costs for k in ['31',*extra]}
    log=defaultdict(list);cashlog=[]
    def tap(field,**item):
        if field=='pbo':cashlog.append(item)
    with patch.object(z.rb.audit,'pbo',intercept):
        z.statistics40(vals,log,extra)
        pair.combine_family(tap)
    assert 130 in found and 419 in found, list(found)
    return (found[130],found[419])
def main():
    if check(panel):return
    assert all(check(p) for p in [plan,*stages])
    seal(panel,'125-families',[z.audit40,pair.A2,ce.c2,d4],dict(method='使用 BZW40 冻结归并及 MS120 冻结归并提取两档全窗收益，分别核实130和419条。另列 CE00—05 与本组含邻档，按双成本10位收益共同去重后合并。PBO按较低Calmar，不能完全复制分轮风险约束。'),variants())
    try:
        x,y=panels();tab=[]
        for family,(names,v) in [('BZW',x),('MS',y)]:
            for j,name in enumerate(names):tab.append(dict(family=family,i=j,name=str(name)))
            z.store(panel/f'{family}.npz',**v)
        save(panel,'groups',tab)
        finish(panel,records=[134,448],unique=[130,419])
    except Exception as err:failed(panel,err);raise
if __name__=='__main__':main()
