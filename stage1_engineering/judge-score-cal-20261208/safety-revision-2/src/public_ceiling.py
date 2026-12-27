"""Read-only upper bound from admitted IDs and unchanged gate. No model scores."""
from common import *
from review_io import once
def main():
    mask=read(OUT/'checks/panels.json')['public']
    g=read(PRE/'protocol-revised.json')['gates']['public']
    ceiling=2*mask['admitted'];minimum=g['valid_directions'][0]
    assert ceiling==2*len(set(mask['ids']))
    once(OUT/'checks/public-availability-bound.json',dict(admitted_pairs=mask['admitted'],max_valid_directions=ceiling,minimum=minimum,possible=ceiling>=minimum,scope='Availability only. Anchor directions counted separately under the frozen gate.'))
if __name__=='__main__':main()
