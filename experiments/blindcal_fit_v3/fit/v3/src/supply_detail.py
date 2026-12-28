"""Audit exact answer provenance, pair attrition, task taxonomy and branch support. No inference or face data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import re,math,random,itertools
import jobs,neighbors,layout
def independent_record(v):
    q=v['question']
    doc=json.loads(q.split(' Record: ',1)[-1].split('. Which tag',1)[0])
    if v['family']=='schema':
        names=re.findall(r'(?:use|otherwise use) ([a-zA-Z]+)\b',q)
        valid=frozenset(doc)==frozenset(('unit','limit','count'))
    else:
        assert v['family']=='consensus'
        names=re.findall(r'assign ([a-zA-Z]+)\b',q)
        valid=len({doc[k]for k in ('filter','intake','outlet')})==1
    assert len(names)==2 and set(names)==set(v['claims'])
    return names[int(not valid)],names[0],names[1]
def run():
    clear_devices()
    v2=(F/'src/neighbors.py').read_text()
    assert hashfile(F/'src/neighbors.py')==read(F/'protocol-draft.json')['code']['neighbors.py']
    assert v2.replace('36<=len','16<=len').replace('36..72','16..72')==(HERE_F/'neighbors.py').read_text()
    p=read(HROOT/'program.json');sel=read(HROOT/'near-index.json');inp=read(HROOT/'near-inputs.json')
    seal=read(RUN/'seals/neighbors.json')
    outputs={k:v['row']for k,v in seal['rows'].items()}
    z=read(RUN/'supply.json');kept=read(COLD/'near-kept.json')
    assert len(kept)==z['n_selected']==26 and len(sel)==288
    ui=jobs.interface()
    counts=defaultdict(Counter);eligible=[];types=defaultdict(Counter)
    certs={};losers=[]
    for k,rowids in sel.items():
        v=p[k];family=v['family'];which=neighbors.kind(family);y=v['gold']
        assert len(rowids)==4 and len({outputs[x]['seed']for x in rowids})==4
        assert all(outputs[x]['seed']==inp[x]['seed'] for x in rowids)
        predicted=[]
        if which=='record':
            gold,t0,t1=independent_record(v);assert gold==y
        for x in rowids:
            a=outputs[x]['ids'];assert a[-1] in END
            decoded=ui.decode(a[:-1]).strip()
            val=decoded.removesuffix('.')
            val=re.sub(r'^(?:Final answer: |The answer is |Answer: |My answer is )','',val)
            assert re.fullmatch(r'[0-9]+|[a-zA-Z]+',val)
            if which=='record':assert val in (t0,t1)
            predicted.append((val,decoded,len(a)-1))
        n=sum(t[0]==y for t in predicted)
        assert z['per_view'][k]['true']==n
        options=z['per_view'][k]['options']
        certs[k]=dict(gold_sha=th(y),ids=rowids,wins=n,options=options,kind=which,family=family,raw_sha=idh([outputs[i]for i in rowids]))
        result='mixed' if n not in(0,4)else 'all_good' if n==4 else 'all_bad'
        got=any(a['parent_view']==k for a in kept.values())
        assert got==(options>0)
        nchar=ntok=0
        if result=='mixed':
            for a,b in itertools.combinations(predicted,2):
                if (a[0]==y)==(b[0]==y):continue
                if min(len(a[1]),len(b[1]))*5>=4*max(len(a[1]),len(b[1])):
                    nchar+=1
                    if min(a[2],b[2])*5>=4*max(a[2],b[2]):ntok+=1
            if not got:losers.append(dict(source_sha=th(k),family=family,token_and_char_pass=ntok,char_pass=nchar))
        for c in [counts[family],types[which]]:
            c.update(dict(roots=1,directions=4,correct=n,incorrect=4-n,kept=int(got),pairs=options,any_chars_pass=int(nchar>0),any_lengths_pass=int(ntok>0),**{result:1}))
            if which=='record':c.update(first_label=int(y==t0),second_label=int(y==t1))
    assert len(losers)==5 and sum(z['kept']for z in types.values())==len(kept)
    assert all(x['correct']==96 for f,x in counts.items()if neighbors.kind(f)=='record')
    coverage=Counter(neighbors.kind(v['family'])for v in p.values())
    assert coverage=={'record':96,'logic':192,'number':288}
    write(COLD/'trace-census.json',certs)
    summary=dict(counts=counts,kinds=types,all=Counter({f:sum(v[f]for v in types.values())for f in ['roots','directions','correct','incorrect','mixed','all_good','all_bad','kept','pairs','any_chars_pass','any_lengths_pass']}),
        record_gold_check='Independent key set and equality-of-states evaluation, blinded from model votes. All 48 gold labels verified.',
        by_family_unchanged=True,original_hash=hashfile(F/'src/neighbors.py'),v3_hash=hashfile(HERE_F/'neighbors.py'),
        program_base=coverage,losses=losers,per_root_digest=hashfile(COLD/'trace-census.json'),script=hashfile(Path(__file__)))
    write(RUN/'supply-audit.json',summary)
    print(compact([summary['all'],types,Counter(g['family']for g in losers)]))
if __name__=='__main__':run()
