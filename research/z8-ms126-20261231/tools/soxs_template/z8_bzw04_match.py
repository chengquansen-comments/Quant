"""BZW04. Replay matched oil notional; ex-post attribution only."""
from .z8_bzw01_model import *
same=root/'matched'
class Fixed:
 def __init__(self,ratio):self.ratio=ratio
 def start(self,b):self.b=b
 def decide(self,i,raw,old,recipe,cap):
  if i>=self.b.start:raw[3]*=self.ratio
  return raw
def real(d,c,k):
 return sum(float(r['oil']) for r in info(d,c,k)[1125:])/175
def paired():
 proto(same,'BZW04',dict(S='BNO月检不改，BZ上市后布油申请乘恒定比例，原审批步长费用和实际成交全部保留'),dict(why='把5期半仓主动择时与同平均敞口下固定缩仓区分开。样本内规模匹配仅归因。',target='上市后175期的实际收盘油仓占净值均值。以H5BZ比原版为初值，最多三次乘校准比，首次差≤0.1个百分点即停止。期间收益不参与拟合。',inputs=[verify(embedded),verify(dst)]),__file__)
 logs=[]
 for c in COST:
  y=real(embedded,c,'H5BZ');k=y/real(trial,c,'F')
  for i in range(1,4):
   name='S'+str(i);runner(same,c,name,Fixed(k))
   x=real(same,c,name);logs.append(dict(cost=c,key=name,scale=k,target=y,real=x,delta=x-y))
   print(logs[-1],flush=True)
   if abs(x-y)<=.001:break
   k=min(1.,k*y/x)
 write(same,'fit',logs);close(same,fit=logs)
if __name__=='__main__':paired()

