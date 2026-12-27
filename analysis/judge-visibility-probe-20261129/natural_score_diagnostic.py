"""Post-hoc first-natural-Score diagnostic; never a qualification gate."""
import collections, json
from pathlib import Path

ROOT=Path('/mnt/kcl/tjy/projects/tsr/engineering/judge-visibility-probe-20261129')
GOLD=json.loads((ROOT/'evidence/gold.json').read_text())

def analyze(model):
    rows=[]
    for unit,g in GOLD.items():
        receipts=[]
        for slot in (0,1):
            p=ROOT/'formal/raw'/model/'unique'/unit.replace('/','__')/f'D{slot}'/'receipt.json'
            r=json.loads(p.read_text())
            positions=sorted(r.get('score_positions',[]),key=lambda x:x['position'])
            receipts.append((r,positions))
        if all(pos for _,pos in receipts):
            scores=[pos[0]['score'] for _,pos in receipts]
            pred=0 if scores[0]>scores[1] else 1 if scores[1]>scores[0] else -1
        else:
            scores=None;pred=-1
        rows.append(dict(unit=unit,family=g['family'],winner=g['human_or_program_winner'],pred=pred,
            correct=int(pred==g['human_or_program_winner']),scores=scores,
            score_counts=[len(pos) for _,pos in receipts],
            cap_hits=[bool(not r['eos'] and r['cap'] and len(r['output_ids'])>=r['cap']) for r,_ in receipts]))
    families={}
    for family in ('anchor','arithmetic','rule','open'):
        z=[r for r in rows if r['family']==family]
        families[family]=dict(n=len(z),correct=sum(r['correct'] for r in z),missing=sum(r['pred']<0 for r in z))
    rule_sources=collections.defaultdict(list)
    for r in rows:
        if r['family']=='rule':rule_sources[r['unit'].split('/')[0]].append(r['correct'])
    return dict(families=families,
        rule_source_units=dict(n=len(rule_sources),correct=sum(all(v) for v in rule_sources.values())),
        directions=len(rows)*2,with_natural_score=sum(c>0 for r in rows for c in r['score_counts']),
        multiple_natural_scores=sum(c>1 for r in rows for c in r['score_counts']),
        cap_hit_directions=sum(v for r in rows for v in r['cap_hits']),rows=rows)

def main():
    out=dict(warning='POST-HOC, NON-QUALIFYING. Use the first naturally emitted in-range Score position even when later text or cap makes the frozen terminal contract invalid. The frozen route remains unchanged; HH400 must not be opened from this diagnostic.',
        method='For each D0/D1 pair, sort archived natural score positions numerically and choose the first. Use its already archived float64 0..5 expected score. No model call, no selection by gold, no new logits. Missing scores and exact ties count wrong.',
        models={m:analyze(m) for m in ('B0','Qwen')})
    p=Path('/mnt/kcl/tjy/projects/tsr/analysis/judge-visibility-probe-20261129/natural-score-diagnostic.json')
    p.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    for m,r in out['models'].items():
        print(m,{k:v for k,v in r.items() if k!='rows'})
if __name__=='__main__':main()
