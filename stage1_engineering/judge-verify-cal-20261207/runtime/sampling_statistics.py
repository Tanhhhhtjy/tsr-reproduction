"""Descriptive breakdown of all pilot draws without changing frozen selection or eligibility."""
from collections import Counter, defaultdict
from io_util import P, read, hash_file, put
def main():
    d=P/'pilot'
    strat=defaultdict(Counter); draw_reasons=defaultdict(Counter)
    selections=read(d/'selection.json')
    manifest=read(d/'raw-manifest.json')
    pair_by_key={k:(p['family'],p['style'],i==p['winner_slot']) for p in read(P/'data/train-pairs.json') for i,k in enumerate(p['keys'])}
    best=defaultdict(Counter); lengths=Counter(); stops=Counter(); bytes_raw=0; row_files=0
    roll={}; n_sources=set()
    for view in selections['views']:
        n_sources.add(view['source'])
        for k in (('family',view['family']),('style',view['style'])):
            tally=strat[k]
            tally.update(views=1,true=int(view['true_ok']),false=int(view['false_ok']),both=int(view['true_ok'] and view['false_ok']))
    for tag,row in manifest.items():
        key,j=tag.split('/');fam,style,pos=pair_by_key[key]
        rfile=d/'raw'/key/(j+'.json');r=read(rfile)
        uid=r['uuid'];steps=len(r['output_ids'])
        m=best[uid]
        m['peak_allocated_bytes']=max(m['peak_allocated_bytes'],r['peak_allocated'])
        m['peak_reserved_bytes']=max(m['peak_reserved_bytes'],r['peak_reserved'])
        m.update(draws=1,tokens=steps)
        stops.update([r['stop']]);lengths.update([steps])
        draw_reasons['true' if pos else 'false'].update([row['decision']])
        roll.setdefault(key,[]).append((int(j),row['decision']=='OK'))
        bytes_raw+=rfile.stat().st_size
        if r['score_sha']:
            row_files+=1;bytes_raw+=rfile.with_suffix('.safetensors').stat().st_size
    assert len(roll)==288 and len(n_sources)==72 and len(manifest)==2304
    cum=[sum(any(eligible and j<k for j,eligible in draws) for draws in roll.values()) for k in range(1,9)]
    assert cum[-1]==read(d/'coverage.json')['qualified']
    put(d/'sampling-statistics.json',dict(coverage_by_family={v:dict(s) for (category,v),s in strat.items() if category=='family'},coverage_by_style={v:dict(s) for (category,v),s in strat.items() if category=='style'},draw_exclusions_by_polarity=draw_reasons,stop_reasons=stops,output_lengths=lengths,gpu_by_uuid=best,raw_receipts_and_scores_bytes=bytes_raw,stored_score_rows=row_files,cumulative_qualified_directions_by_draw_count=cum,manifest_sha=hash_file(d/'raw-manifest.json'),selection_sha=hash_file(d/'selection.json')))
if __name__=='__main__':main()
