"""JY22. Stability of the marginal return from freeing passive reserves."""
from .z8_jy_filltiming_r1 import *
D22=loc('cycle')
slices=[('all',0,1300),('pre',0,982),('post',982,1300),('postEarly',982,1206),('last',1206,1300)]
def run():
    D22.mkdir(exist_ok=True);p=read_json(A17/'protocol.json')
    p.update(strategy_id='Z8.JY22-cycle',strategy_version='0.1.0',variants={k:'Z8.'+k+'@0.1.0'for k in names17},data_visibility=dict(source={f.name:verified(f)for f in [B21,D20,A17,B17,P17]},script=digest(Path(__file__))))
    p['parameters'].update(pairing='事后检验。以各自关闭被动预留释放为对照，拆分HYPE前、入篮前224期及最后94期，按5/21/42快线阶段及63期双核势能方向分层。阶段外不可倒推。首端完整不重叠94期，在两个时期单独切窗，平均双成本净对数差，配对符号检验并Holm校正。另看16D相对16同窗正常及延迟。清点未全成、缺口金额与当期回收。只使用研究回放。')
    freeze(D22,p);print('sealed',flush=True)
    matrix=[];report=[];monthly=[];wins=[];tests=[];samples={};detail=[];check=[]
    m=np.load(study/'clock.npz');ds=m['dates'].tolist();f=m['price'][:2,63:]-m['price'][:2,:-63]
    energy=np.r_[np.full(63,-1),2*(f[0]>0)+(f[1]>0)][:1300]
    for c in cost:
        original=real(c,'J01')
        for k in names17[1:]:
            a=real(c,k);b=readlong(c,k,'noRefund');r=ret(a)-ret(b)
            for ph,l,h in slices:
                tag=dict(cost=c,key=k,period=ph)
                for code,t in [('energy',energy)]+[(str(w),m['mix'+str(w)])for w in [5,21,42]]:
                    for j0 in range(4):
                        idx=np.flatnonzero(t[l:h]==j0)+l
                        if len(idx):matrix.append(dict(**tag,group=code,state=j0,**attr(a,b,idx)))
                report.append(dict(**tag,**attr(a,b,np.arange(l,h))))
            for case in ['native','single']:
                x=readshort(c,k,case);j0=readshort(c,'J01',case)
                for month in sorted(set(d0[:7]for d0 in ds[1206:-1])):
                    idx=np.flatnonzero([u[:7]==month for u in ds[1206:-1]])
                    monthly.append(dict(cost=c,key=k,case=case,month=month,issuer=','.join(sorted(set(j0['assets'][idx]))),**attr(x,j0,idx)))
            for s in ['native','single','noRefund']:
                x=readshort(c,k,s);b0=readshort(c,'J01',s)
                for q,n in enumerate(['BTC','ETH','SOL','HYPE']):
                    detail.append(dict(cost=c,key=k,case=s,coin=n,delta=(x['coin']-b0['coin'])[:,q].sum()))
        for label in ['normal','single','trulyNoBNO','exOilLag','passive','Dminus16','Dminus16late']:
            for k in (['JY16D']if label.startswith('Dminus')else names17[1:]):
                s={'passive':'normal','Dminus16':'normal','Dminus16late':'single'}.get(label,label)
                x=readlong(c,k,s)
                b=readlong(c,'JY16',s)if label.startswith('Dminus')else readlong(c,k,'noRefund')if label=='passive'else readlong(c,'J01',s)
                z=ret(x)-ret(b)
                for ph,l,h in slices:
                    q=np.arange(l,h)
                    n=attr(x,b,q)
                    check.append(dict(cost=c,key=k,period=ph,case=label,**n))
                    if ph not in ['pre','post']:continue
                    for start in range(l,h-93,94):
                        v=z[start:start+94].sum()
                        wins.append(dict(cost=c,key=k,period=ph,case=label,start=ds[start],end=ds[start+94],log=v))
                        samples.setdefault((k,label),{}).setdefault(start,[]).append(v)
    for (k,label),d0 in samples.items():
        z=np.array([np.mean(v)for v in d0.values()]);z=z[np.abs(z)>1.e-10];n=len(z);u=int(sum(z>0))
        tests.append(dict(key=k,case=label,wins=u,n=n,p=signprob(n,u)))
    holm(tests)
    for name,t in [('marginal',report),('stages',matrix),('months',monthly),('windows',wins),('sign',tests),('coins',detail),('paired',check)]:rowsave(D22,name+'.csv',t)
    finish(D22,dict(orders=False,forward=0));print(verified(D22))
if __name__=='__main__':run()
