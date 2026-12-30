"""BZW25 separate robustness checks of round-two training leader and its no-monitor ablation."""
from .z8_bzw24_lock import *
pair25=root21/'05b-second-round'
def validate_pair():
 if ready21(pair25):return
 for d in (d22,d24,d25):check21(d)
 ref=meta21(d22)['winner'];cfg=models22[ref];twin=simple24()[1]['24F']
 assert ref=='22H'and cfg.cycle=='held'and twin==replace(cfg,guard='none')
 winner=max(meta21(d24)['screen'],key=lambda k:min(t['calmar'] for t in meta21(d24)['screen'][k].values()))
 assert winner=='24T'
 choices={winner:simple24()[1][winner],ref:cfg,'24F':twin}
 freeze21(pair25,'25-control',choices,[d24,d25,check],__file__,dict(fixed='Added before unblinding late scores. Did not change round-four lock. Compare the training leader from round two and removal of its monitor on single-day delay and removal of oil. Also run 84/126 and partial/stuck for the round-two leader and 24T, the best dual design Calmar of the fourth round. Controls only. No ranking updates.'))
 for c in costs9:
  for k,rule in choices.items():
   if k==meta21(d24)['winner']:continue
   for q in ('single','half3','stuck') if k in (winner,ref) else ('single',):
    if (pair25/(c+'-'+k+'-'+q+'.npz')).exists():continue
    with contextlib.redirect_stdout(io.StringIO()):replay_checked()(pair25,c,k,Basket(rule),q)
   for n,model,j in [(k+'-noBNO',rule,3)]+([(k+'-84',replace(rule,h=84),-1),(k+'-126',replace(rule,h=126),-1)] if k in (winner,ref) else []):
    if (pair25/(c+'-'+n+'.npz')).exists():continue
    with contextlib.redirect_stdout(io.StringIO()):replay_checked()(pair25,c,n,Basket(model,j))
   print('ready',k,c,flush=True)
 done21(pair25,role='confirmation of 22H, 24F and 24T; secondary tests')
if __name__=='__main__':validate_pair()

