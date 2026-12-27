"""Link only allowed judging receipts. No answer text or evaluation prose exported."""
import sys,re,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,F,A,read,pin,h,seen,save,Counter
import cues
def stats(items):
    return dict(n=len(items),explicit=sum(x['explicit'] for x in items),any_cue=sum(x['any_cue'] for x in items),distinct_text=len({x['prose_hash'] for x in items}))
def pairs(rows,c):
    found=[]
    for r in rows:
        if r['head']!='N':continue
        ok=[t for t in r['top'] if t['grade']=='Y']
        if not ok:continue
        assert len(ok)==1
        a,b=c[r['top'][0]['key']],c[ok[0]['key']]
        def unit(v):
            if a[v] and b[v]:return 'both'
            if a[v]:return 'bad_only'
            if b[v]:return 'good_only'
            return 'neither'
        found.append(dict(root=r['root'],arm=r['arm'],same_hashed_text=a['prose_hash']==b['prose_hash'],
             explicit=unit('explicit'),broad=unit('any_cue'),all_tied=r['m']==r['k']))
    return found
def pair_summary(vals):
    return dict(n=len(vals),same_text=sum(x['same_hashed_text'] for x in vals),
                explicit=Counter(x['explicit'] for x in vals),broad=Counter(x['broad'] for x in vals))
def main():
    pin(Path(__file__).resolve())
    for ln in pin(R/'checks/cues-pre.sha256').decode().splitlines():
        sha,k=ln.split()
        assert hashlib.sha256(pin((R/k).resolve())).hexdigest()==sha
    fixtures=cues.tests()
    data=[r for r in read(R/'checks/joined.json') if r['arm'].startswith('fresh')]
    approved={r['root'] for r in data}
    allowed={t['key']:t for t in read(F/'run/slots.json') if t['root'] in approved and t['excluded'] is None}
    assert len(approved)==459 and len(allowed)==5592
    rows={r['key']:r for r in read(F/'run/scores.json') if r['key'] in allowed}
    assert set(rows)==set(allowed)
    marks={}
    for unit in ('j0','j1','j2','j3'):
        doc=read(F/'raw'/(unit+'.json'))
        for k,r in rows.items():
            if r['shard']!=unit:continue
            z=doc['rows'][r['n']]
            assert z['id']==k and r['sha']==z['output_hash']==h(z['text'])
            s=allowed[k];assert s['root']==r['root']
            match=list(re.finditer(r'\bScore:\s*([^\s]+)',z['text'],re.I))
            assert len(match)==1 and float(match[0].group(1))==r['score']
            prose=z['text'][:match[0].start()]
            explicit,broad=cues.parse(prose)
            marks[k]=dict(arm='fresh_'+s['arm'],slot=s['slot'],root=s['root'],score=r['score'],
               source=r['sha'],prose_hash=h(prose),explicit=explicit,any_cue=broad)
        del doc
    assert set(marks)==set(allowed)
    out={};all_pairs=[]
    for arm in ['fresh_h','fresh_b']:
        sub=[r for r in data if r['arm']==arm]
        vals=[x for x in marks.values() if x['arm']==arm]
        first={t:stats([marks[r['top'][0]['key']] for r in sub if r['head']==t]) for t in ('Y','N','U')}
        a=pairs(sub,marks);all_pairs+=a
        out[arm]=dict(full=stats([v for v in vals if v['score']==5]),lower=stats([v for v in vals if v['score']<5]),
            first=first,known_pairs=pair_summary(a),all_tied_known_pairs=pair_summary([u for u in a if u['all_tied']]))
        print(arm,out[arm])
    save('checks/cue-flags.json',marks);save('checks/cue-pairs.json',all_pairs)
    save('checks/cues.json',dict(pins=seen,results=out,fixtures=fixtures))
if __name__=='__main__':main()
