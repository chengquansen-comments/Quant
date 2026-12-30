"""Offline independent recheck. Do not modify frozen outputs. Run in Quant root."""
import argparse
from .z8_bzr06_audit import *
def test():
 ledger=[];events=[]
 for d in (feed,rank,trial,opt,check,audit):
  h=verify(d)
  assert read_json(cat(d))['artifacts_sha256']=={'protocol.json':digest(d/'protocol.json'),'results.json':h}
  src=read_json(d/'protocol.json')['code']if d in (feed,rank)else read_json(d/'protocol.json')['data_visibility']['code']
  if isinstance(src,str):src={('z8_bzr01_feed.py'if d==feed else 'z8_bzr02_rank.py'):src}
  for file,expected in src.items():assert digest(Path(__file__).with_name(file))==expected,file
 print('Verified historical inputs, manifests, code and results.')
 a.valid(a.T);a.valid(n.W1)
 p=read_all()
 t=inputs()
 assert min(np.diff(t.b[:,0]))==max(np.diff(t.b[:,0]))==60000
 f=np.load(feed/'ticks.npz')['fund']
 times=np.rint(f[:,0]/1000.)*1000
 vals=t.series[:,int(t.start):];mark=t.mark
 np.testing.assert_allclose(vals[1]/vals[1,0],mark/mark[0],atol=1.e-11)
 daily=np.array([np.sum(-f[(times>stamp(d))&(times<=stamp(e)),1]*f[(times>stamp(d))&(times<=stamp(e)),2]) for d,e in zip(t.dates[int(t.start):],t.dates[int(t.start)+1:])])
 np.testing.assert_allclose(vals[2,1:]/vals[2,:-1],(mark[1:]+daily)/mark[:-1],atol=1.e-12)
 monthly=readtab(rank,'monthly')
 for c in COST:
  np.testing.assert_array_equal(p[c,'E']['nav'],a.eng.load(a.T/f'{c}-109b.npz')['nav'])
  for k in ['F','G','P','T','M','C']:
   a0=p[c,k];np.testing.assert_array_equal(a0['book'][:1125],p[c,'E']['book'][:1125])
   np.testing.assert_allclose(ret(a0),a0['rows'][:,:3].sum(1),atol=1.e-10)
   t0=info(trial,c,k);m={r['date'][:7]:r['winner']for r in monthly if r['key']==arms[k][0]}
   assert all(m[row['date'][:7]]==row['winner']for row in t0[1125:])
   assert min(a0['book'][:,4]/S-a0['prior'])>=-1.e-9
  for k in ('F','T','P','G'):
   trades=readtab(trial,c+'-'+k+'-fills')
   for r in trades:
    old,qty,order,filled,price,fee,current,prior,cash,net=(float(r[f])for f in 'old qty order filled limit fee mark1 mark0 funding pnl'.split())
    assert abs(qty-old-filled)<1e-7 and abs(filled)<=abs(order)+1.e-7
    # Reconstruct every passive fill independently, then charge each settlement to that instant's prior inventory.
    start=stamp(r['date']);stop=stamp(r['end']);first=float(r['first']);last=float(r['last'])
    ft=times[(times>start)&(times<=stop)]
    j,h=np.searchsorted(t.b[:,0],[stamp(r['end'],True),stop])
    bars=t.b[j:h];side=np.sign(order)
    venue=(bars[:,3]<price-1.e-8) if side>0 else (bars[:,2]>price+1.e-8)
    notional=bars[:,6]-bars[:,7] if side>0 else bars[:,7]
    supply=np.floor(notional/price*(1. if c=='main'else .5))*venue/100
    lots=float(r['executable'])
    if side>0 and price*lots<5:lots=0
    levels=np.minimum(lots,supply.cumsum())*side
    assert abs(levels[-1]-filled)<1.e-7,(r['date'],levels[-1],filled)
    qtys=np.diff(np.r_[0.,levels]);nz=np.flatnonzero(abs(qtys)>1.e-9)
    assert (not len(nz)and first==last==0)or (bars[nz[0],0]==first and bars[nz[-1],0]==last)
    for ii in nz:ledger.append(dict(key=k,cost=c,decision=r['date'],utc_ms=int(bars[ii,0]),qty=qtys[ii],limit=price,bar_available=supply[ii],post=old+levels[ii]))
    steps=np.r_[0.,levels][np.searchsorted(bars[:,0],ft)]
    per=-f[(times>start)&(times<=stop),1]*f[(times>start)&(times<=stop),2]
    paid=per@(old+steps)
    for timestamp,w,unit in zip(ft,steps,per):
     events.append(dict(key=k,cost=c,decision=r['date'],utc_ms=int(timestamp),qty=old+w,cashPerUnit=unit,net=(old+w)*unit if k!='G'else 0.))
    assert abs(cash-(paid if k!='G'else 0.))<1.e-6,(c,k,r['date'])
    assert abs(old*(current-prior)+filled*(current-price)-fee+cash-net)<1.e-7
 proof=rt/'proof';proof.mkdir(parents=True,exist_ok=True)
 for tag,records in [('fills',ledger),('funding',events)]:
  if (proof/(tag+'.csv')).exists():
   assert readtab(proof,tag)==[{k:str(v)for k,v in row.items()}for row in records]
  else:write(proof,tag,records)
 print('Index, monthly selections, legacy prefix, reserve, signed fills, funding and PnL verified.')
def compare(path,key,c,policy=None,scene='normal',signal='BNO',method='fund'):
 x,y,z,l=run(c,key,signal,method,policy,scene)
 ref=loadp(path,c,key)
 for col,value in {**x,'book':y['book'],'approval':z['approval']}.items():
  np.testing.assert_allclose(value,ref[col],rtol=1.e-11,atol=1.e-9)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['verify','market','all']);args=ap.parse_args();test()
 if args.mode=='verify':return
 for c in COST:
  for k,(sig,method)in arms.items():compare(trial,k,c,signal=sig,method=method)
  if args.mode=='all':
   for k in modes:compare(opt,k,c,Policy(k))
   for tag,w in [('low',15),('high',30)]:compare(check,tag,c,Test(leader(),w))
   for sc in ('single','half3','stuck','noOil','total'):
    for k in ('F',leader()):
     if sc=='total'and k=='F':continue
     pol=None if k=='F'and sc!='noOil'else Test(k,drop=3 if sc=='noOil'else None)
     compare(check,k+'-'+sc,c,pol,sc if sc in ('single','stuck','half3')else 'normal','BZtotal'if sc=='total'else 'BNO')
if __name__=='__main__':main()

