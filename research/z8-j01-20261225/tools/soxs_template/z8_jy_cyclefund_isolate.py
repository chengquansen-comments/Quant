"""Post-table controls. No selection or promotion from these paths."""
from .z8_jy_cyclefund_validate import *
diag34=loc34('isolate')
arms34={'JY34-C':'保留加密预算减仓，取消V7额外减仓','JY34-V':'保留V7预算减仓，取消加密额外减仓','JY34-N':'仅核三仓旧新义务与第三仓新增，不额外减存量','JY36-R':'仅把修复让位叠在33L，不加JY34限制','JY34-E':'用已持加密和待买替换原始加密申请，计入V7当前目标再做存量限制。加密新增留待原审批。'}
def audit34(c,k,s):
    class Restricted(Budget):
        def third(self,old,a,q,cap):
            if k!='JY36-R':return super().third(old,a,q,cap)
            if self.wood<=1.e-10:return a
            v=np.asarray(old);x=np.asarray(a)
            q['returning']=1;q['refund']=max(q['refund'],self.wood)
            keep=np.where(x*v>0,np.sign(x)*np.minimum(abs(v),abs(x)),0.)
            inc=abs(x-keep).sum()
            if inc<=1.e-12:return a
            self.thirdcut=min(self.wood,inc)
            return keep+(x-keep)*(1-self.thirdcut/inc)
        def remember(self,*a):
            if k=='JY36-R':self.on=False
            return super().remember(*a)
    src=inspect.getsource(Budget.apply)
    if k in ['JY34-N','JY36-R']:src=only(src,'if self.hair>1.e-12:','if False:')
    if k=='JY34-E':src=only(src,'core=stress34(raw)','core=stress34(np.r_[abs(self.pos[:4])+self.pending[:4],raw[4:]])')
    if k=='JY34-C':src=only(src,'new=min(fv,1-self.hair)','new=fv')
    if k=='JY34-V':src=only(src,'common[:4]=np.sign','unused=np.sign')
    import textwrap
    env=dict(globals());exec(compile(textwrap.dedent(src),'<separate>','exec'),env)
    Restricted.apply=env['apply']
    return d.locally(run34,Budget=Restricted)(c,'JY36' if k=='JY36-R'else 'JY34',s)
def run():
    d.locally(begin34,v34=v34|{k:pid(k) for k in arms34})(diag34,'isolate',dict(source=verified(base34),arms=arms34,case=['normal','single','native'],hypothesis='首轮主成本V7现金差较大。按机制撤销检查V7与加密的收益损失和压力，确认是否把尚未批准的加密新单当成必须承受的损失。事后拆解只作反证，并入60局部试验族，不作新候选。'))
    boot();rows=[]
    for s in ['normal','single','native']:
        if s=='native':nt.prepare_native()
        for c,k in product(cost,arms34):
            x=audit34(c,k,s);f=f'{s}-{c}-{k}.npz'
            store(diag34/f,**x);print(f,flush=True)
            rows.append(dict(key=k,cost=c,case=s,file=f))
    rowsave(diag34,'index.csv',rows);finish(diag34,dict(orders=False,forward=0,selection=False));print(verified(diag34))
if __name__=='__main__':run()
