"""Resume an interrupted, frozen empty round without replacing its protocol."""
from . import z8_mua_book as study
def run():
    original=study.freeze
    def verified(p,refs,detail):
        if not(p/'protocol.json').exists():
            return original(p,refs,detail)
        assert not(p/'failed_run.json').exists()
        prior=study.read(p/'protocol.json')
        assert prior['parameters']['detail']==detail
        assert prior['variants']==study.ids|study.extra
        assert prior['data_visibility']['parents']=={str(q.relative_to(study.R)):study.digest(q/'results.json')for q in refs}
        for key,h in prior['data_visibility']['code'].items():
            assert study.digest(study.Path(__file__).with_name(key))==h
        assert len(list(p.iterdir()))==1
        print('verified frozen protocol',p.name,study.digest(p/'protocol.json'),flush=True)
    with study.patch.object(study,'freeze',verified):
        study.run()
if __name__=='__main__':run()
