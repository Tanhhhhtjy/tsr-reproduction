"""An allowlisted direction capability, required upstream of any model-facing call."""
from corpus import *
from collections import defaultdict
STAGES={'render','batch_witness','cache','cache_read','replay','kl','drift','train','evaluate'}
def minimum_complete(n):
    if not 1<=n<=5105:raise ValueError('invalid human supply')
    return (4850*n+5104)//5105
def closed_exclusions(units,decisions):
    excluded={k for k,v in decisions.items() if v.startswith('EXCLUDE:')}
    if not excluded<={u['id'] for u in units}:raise ValueError('unknown adjudicated unit')
    buckets=defaultdict(set)
    for u in units:
        for t in u['targets']: buckets[u['question'],t].add(u['id'])
    byid={u['id']:u for u in units}
    pending=list(excluded)
    while pending:
        u=byid[pending.pop()]
        for t in u['targets']:
            for other in buckets[u['question'],t]-excluded:
                pending.append(other);excluded.add(other)
    return excluded
class Admission:
    def __init__(self,units,excluded):
        self.index={}
        for u in units:
            if u['cohort']=='historical_closed' or u['id'] in excluded:continue
            for i,k in enumerate(u['keys']):
                if k in self.index:raise ValueError('ambiguous direction')
                self.index[k]=(u,i)
    @classmethod
    def from_protocol(cls,expected_protocol_sha):
        path=OUT/'protocol-revised.json'
        if not expected_protocol_sha or fh(path)!=expected_protocol_sha:
            raise ValueError('amendment not pinned')
        p=read(path)
        if p['parent_frozen_sha256']!=fh(BASE/'protocol.json'):
            raise ValueError('parent changed')
        for rel,expected in p['safety_revision']['artifacts'].items():
            if fh(OUT/rel)!=expected:raise ValueError('amendment dependency changed')
        return cls.from_seal(p['safety_revision']['artifacts']['exclusions.json'])
    @classmethod
    def from_seal(cls,expected):
        e=OUT/'exclusions.json'
        if not expected or fh(e)!=expected:raise ValueError('unapproved seal')
        s=read(e)
        if s['inventory_sha256']!=fh(OUT/'inventory.json') or s['decisions_sha256']!=fh(OUT/'decisions.json'):
            raise ValueError('input or vote join changed')
        units=read(OUT/'inventory.json')
        flags=read(OUT/'screened-flags.json');dec=read(OUT/'decisions.json')
        if set(dec)!={r['id'] for r in flags} or s['flags_sha256']!=fh(OUT/'screened-flags.json'):
            raise ValueError('pending or invalid review')
        ex=closed_exclusions(units,dec)
        if ex!=set(s['excluded_units']) or 'human/2796' not in ex:raise ValueError('mask mismatch')
        return cls(units,ex)
    def dispatch(self,stage,key,unit_id,question,targets,callback):
        if stage not in STAGES or key not in self.index:raise PermissionError('denied before rendering')
        u,i=self.index[key]
        if unit_id!=u['id'] or th(question)!=u['question'] or list(map(th,targets))!=u['targets']:
            raise PermissionError('changed context/peer/target')
        if stage in {'evaluate'} and u['cohort'] not in {'public','pool','anchor'}:raise PermissionError('panel isolation')
        if stage in {'train','cache','cache_read','replay','drift','kl','batch_witness'} and u['cohort'] not in {'human','program'}:
            raise PermissionError('train/eval isolation')
        return callback(key,question,targets[i])
def overlay(units,drop,blocks,events):
    byid={r['id']:r for r in units}
    program_by_source=defaultdict(list)
    for p in events:program_by_source[p['source']].append(p)
    ordered=sorted(program_by_source,key=lambda k:th('VerifyCal/V2/order/'+k))
    bystep={(2*j+1)*1277//(2*576):k for j,k in enumerate(ordered)}
    planned=[]
    for i,b in enumerate(blocks):
        human=[]
        for h in b['human']:
            uid='human/'+str(h['row']);allowed=bool(h['safety_mask']) and uid not in drop
            if allowed:assert uid in byid
            human.append(dict(position=h['position'],row=h['row'],weight=h['weight'],winner_slot=h['winner_slot'],safety_allowed=allowed))
        source=bystep.get(i)
        program=[dict(view=p['id'],safety_allowed='program/'+p['id'] not in drop) for p in sorted(program_by_source.get(source,[]),key=lambda p:p['variant'])]
        planned.append(dict(step=b['step'],human=human,program=program,source=source,kl=b['kl'],human_divisor=4))
    return planned

def check_training_bank(admission,mark_by_key):
    allowed={k for k,(u,_) in admission.index.items() if u['cohort'] in ('human','program')}
    if set(mark_by_key)!=allowed:raise ValueError('missing, additional or excluded cache direction')
    human={u['id']:u for u,_ in admission.index.values() if u['cohort']=='human'}
    active={k for k,u in human.items() if all(mark_by_key[d] is not None for d in u['keys'])}
    if len(active)<minimum_complete(len(human)):raise ValueError('insufficient complete human pairs')
    return active
