"""Sequential analysis on sealed paths. No additional replay."""
from .z8_mum_batch import init,reserve
import importlib,gc,time,sys
def run():
    init()
    with reserve(maximum=1,per_process_mib=1100) as info:
        print('analysis',info,flush=True)
        for name in sys.argv[1:]or ('attribution','switch','family','merge','audit','report'):
            print('run',name,time.strftime('%H:%M:%S'),flush=True)
            stage=importlib.import_module('.z8_mum_'+name,__package__)
            stage.run()
            gc.collect()
if __name__=='__main__':run()
