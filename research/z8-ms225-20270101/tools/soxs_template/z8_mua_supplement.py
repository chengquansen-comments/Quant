"""Use the complete sensitivity replay after verifying the retained, incomplete first export."""
from . import z8_mua_challenge150_r1 as rerun,z8_mua_family150 as family,z8_mua_audit150 as review
def run():
    assert rerun.sealed(rerun.check150)
    family.check150=review.check150=rerun.check150
    family.run()
    review.run()
if __name__=='__main__':run()