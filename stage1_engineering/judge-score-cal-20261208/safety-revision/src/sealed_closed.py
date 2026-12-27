"""Opaque screening of future blind panel before dispatch; no truth/labels, stdout or text output."""
from collections import defaultdict
from corpus import *
from screen import hits
def inspect():
    path=V/'data/blind-directions.json'
    parent=read(BASE/'protocol.json')
    if fh(path)!=parent['input_pins'][str(path.relative_to(ROOT))]:raise ValueError('sealed bundle changed')
    buckets=defaultdict(list)
    for r in read(path):
        assert set(r)=={'key','question','target'}
        buckets[th(r['question'])].append(r)
    assert len(buckets)==384 and all(len(v)==2 for v in buckets.values())
    bad=set()
    for q,rows in buckets.items():
        c=case('closed',q,rows[0]['question'],[r['target'] for r in rows],[r['key'] for r in rows])
        if hits(c):bad.update(c['keys'])
    return dict(status='CLEAR' if not bad else 'HOLD_SEALED_FOR_REVIEW',blind_units=len(buckets),directions=768,
        flagged_directions=len(bad),rule_source=fh(OUT/'src/screen.py'),blind_package=fh(path),gold_opened=False,
        content_disclosed=False)
if __name__=='__main__':write(OUT/'checks/sealed-closed.json',inspect())

class SealedPanel:
    """Construct in a separated reader; do not import the label/source map."""
    def __init__(self,expected_protocol_sha):
        from guard import Admission
        Admission.from_protocol(expected_protocol_sha)
        cert=read(OUT/'checks/sealed-closed.json');p=V/'data/blind-directions.json'
        if cert['status']!='CLEAR' or cert['blind_package']!=fh(p):
            raise PermissionError('sealed panel unavailable')
        blocked=set(read(OUT/'exclusions.json')['excluded_units'])
        denied={(r['question'],t) for r in read(OUT/'inventory.json') if r['id'] in blocked for t in r['targets']}
        self.data={r['key']:r for r in read(p)}
        if any((th(r['question']),th(r['target'])) in denied for r in self.data.values()):
            raise PermissionError('a previously excluded direction is duplicated on this panel')
    def dispatch(self,key,callback):
        if key not in self.data:raise PermissionError('unknown sealed direction')
        r=self.data[key]
        return callback(key,r['question'],r['target'])
