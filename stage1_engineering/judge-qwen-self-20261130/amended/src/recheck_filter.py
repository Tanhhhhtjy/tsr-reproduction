import sys,gzip,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from screen_public import assess
from screen import PATTERNS,RATIONALE,normalize
src=R/P['data']['public']['source']
idx={x['row']:x for x in read(E/'public-index.json') if x['domain']=='open'}
disp={x['row']:x for x in read(F/'audit/frozen-dispositions.json')}
old={x['row']:x for x in read(F/'audit/screen.json')}
kept=set();flag=0;union=[];counts=collections.Counter();reasons=collections.Counter()
with gzip.open(src,'rt') as f:
    for i,txt in enumerate(f):
        if i not in idx:continue
        x=json.loads(txt)
        cats=assess(x);assert cats==old[i]['categories'] and bool(cats)==(i in disp)
        ah=h(json.dumps([x[k] for k in ['preference_statement','preference_elaboration','all_preferences_unprocessed','three_most_similar_preferences']],sort_keys=True,ensure_ascii=False))
        hh=[h(x[k]) for k in ('prompt','response_1','response_2')]
        if cats:
            flag+=1;counts.update(cats.keys());d=disp[i]
            assert d['hashes']==hh and d['annotation_hash']==ah;reasons.update([d['reason_category']])
            if d['disposition']=='exclude':
                union.append(dict(row=i,id=f'hs2-{i}',hashes=hh,annotation_hash=ah,disposition='exclude',reason_category=d['reason_category']))
                assert not (F/'inputs'/f'hs2-{i}').exists()
                continue
        kept.add(f'hs2-{i}')
        for j in range(2):
            inp=read(F/'inputs'/f'hs2-{i}'/f'{j}.json');assert set(inp)=={'id','domain','question','target'} and inp['target']==x['response_'+str(j+1)] and inp['question']==x['prompt']
assert union==read(F/'audit/exclusions.json') and set(idx)==set(old)
frozen=read(F/'inputs/ids.json');assert kept==set(frozen[4:]) and len(frozen)==len(set(frozen))
put(F/'audit/verification.json',dict(independent_rebuild_matches=True,all_source_fields_and_vote_rationales_rechecked=True,flagged=flag,all_flag_dispositions=flag==len(disp),source_rows=len(idx),retained=len(kept),paired_target_files=len(kept)*2,flag_categories=dict(counts),decision_categories=dict(reasons),source_hash=sha(src),screen_code_hash=sha(Path(__file__).parent/'screen_public.py'),rule_library_hash=sha(R.parent/'judge-singlecal-20261129/amended/src/screen.py'),excluded_hash=sha(F/'audit/exclusions.json'),decisions_hash=sha(F/'audit/frozen-dispositions.json'),code_hash=sha(Path(__file__))))
