"""Physical endpoints for open human KL and BT. No forced response, no numeric target.
Use PairCal's longest complete token strictly before the marker even if an inline
space and 'Score' happen to be a single token. Raw native history survives unchanged.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import templates
def one(ui,render,record):
    ids=record['ids']
    if not ids:return None,'invalid'
    coords=ui.coordinates('B',ids)
    if coords is None:return None,'invalid'
    a,b=coords
    assert a<b and ids[a] in range(15,21) and ids[b]in range(15,21)
    prior=ui.decode(ids[:a])
    prose=prior[:prior.rindex('Score A:')]
    if not prose.strip():return None,'body'
    idx=next(j for j in range(a,-1,-1)if prose.startswith(ui.decode(ids[:j])))
    if not idx:return None,'body'
    held=prose[len(ui.decode(ids[:idx])):]
    if held.strip():return None,'partial-body'
    assert not prose.startswith(ui.decode(ids[:idx+1]))
    if any(x in ui.special for x in ids[:b]):return None,'special'
    if len([u for u in prose.splitlines()if u.strip()])>3 or templates.contaminated(prose):return None,'style'
    return {**templates.compact_layout(render),'suffix':ids[:b],'coords':list(coords),'length':idx},'ok'
def signed_human(ui,k,v,tq,tb,seq,block,replies):
    if not templates.natural_focus(block):return None,'focus'
    orders=[]
    for j in (0,1):
        tape,reason=one(ui,tb[j],replies[j])
        if tape is None:return None,reason
        orders.append(tape)
    return dict(key=k,winner=v['winner'],orders=orders,focus=templates.sequence(tq,eosfree(seq))),'ok'
