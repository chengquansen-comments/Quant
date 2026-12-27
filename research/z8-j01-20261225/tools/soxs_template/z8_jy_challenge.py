"""JY supplemental counterfactuals. No model selection."""
from .z8_jy_stress import *
Y=dest('jy-challenge')
def scale(c,k,q):
    def bound():
        raw=binder()
        return raw.replace('r=mult[at];fv=',f'common[:4]*={q!r};r=mult[at]*{q!r};fv=')
    return d.locally(replay,binder=bound)(c,k)
def run():
    stage(Y,'challenge',dict(test='事后核查。将正式J01或核心对照的原两核心目标同比缩小以匹配联合版实际平均总名义，第三仓沿原条件，冻结原授权占用。只按名义误差迭代四次，容限0.10个百分点，若原基线较低改缩候选。全窗归因不可交易。另重放上轮报告文字中的[658,900)和程序使用的[658,779)两个不同区间，JY04与JY05再撤销历史三次SOL贡献日上的全部D25及全程仅SOL不让价。仅反证，不能作为新规则。',variants=[f'Z8.{k}-{s}@0.1.0'for k in pairs0 for s in ['equal','long','common','dates','noSOL']]))
    init();tab=[];match=[]
    ds=d.du.dates
    assert [ds[i]for i in [658,779,900]]==['2024-05-20','2024-11-11','2025-05-08']
    ix=[ds.index(t)for t in ['2023-12-27','2024-11-25','2026-08-27']]
    sol=list(quote.coins).index('SOL')
    for c in cost:
        for k,(a,b)in pairs0.items():
            base=loadp(c,a);ref=loadp(c,'J01');cand=loadp(c,k)
            for s in ['long','common']+(['dates','noSOL']if k in ['JY04','JY05']else []):
                if s in ('long','common'):z=replay(c,k,omit=[(658,900 if s=='long'else 779)])
                else:
                    code=inspect.getsource(replay).replace("if rotate and w.startswith","if rotate and ("+("i not in ix"if s=='dates'else"j!=sol")+") and w.startswith")
                    env=dict(globals(),ix=ix,sol=sol)
                    exec(compile(code,'<JY exclusions>','exec'),env)
                    z=env['replay'](c,k)
                store(Y/f'{c}-{k}-{s}.npz',nav=z['nav'],cal=z['cal'],book=z['book'])
                for ph,l,h in spans:
                    tab.append(dict(cost=c,key=k,case=s,phase=ph,vsCore=funds.core.stats(z,base,l,h)['relative'],vs02=funds.core.stats(z,loadp(c,'JY02'),l,h)['relative'],**funds.core.stats(z,ref,l,h)))
            mean=lambda x:x['book'][:,8].mean()/size
            for root in ['J01']+([a]if k in focal else []):
                orig=loadp(c,root);left=mean(cand)>mean(orig);who=k if left else root
                high,low=sorted([mean(cand),mean(orig)],reverse=True)
                q=1-(high-low)/(loadp(c,who)['book'][:,6:8].sum(1).mean()/size)
                for j in range(4):
                    z=scale(c,who,float(min(1.,q)));err=mean(z)-low
                    if abs(err)<=.001 or j==3:break
                    q-=err/(z['book'][:,6:8].sum(1).mean()/size)
                store(Y/f'{c}-{k}-match-{root}.npz',nav=z['nav'],cal=z['cal'],book=z['book'])
                u,b0=(z,orig)if left else(cand,z)
                match.append(dict(cost=c,key=k,root=root,scaled=who,factor=q,error=err,ok=int(abs(err)<=.001),candidate=mean(u),control=mean(b0),relative=funds.core.stats(u,b0,0,1300)['relative'],ddDiff=funds.core.stats(u,b0,0,1300)['dd']-funds.core.stats(b0,b0,0,1300)['dd']))
            print(c,k,flush=True)
    rowsave(Y,'match.csv',match);rowsave(Y,'exclusions.csv',tab)
    finish(Y,dict(orders=False,forward=0));print(verified(Y))
if __name__=='__main__':run()
