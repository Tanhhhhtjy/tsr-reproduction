from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
from cards import B,V
import pyarrow.parquet as pq
sys.path.insert(0,str(S1))
from assets import qa_rows
FAMILIES=('A','B','MATH','V')
def main():
    assert all(filehash(p)==h for p,h in PINS.items())
    public=read(W/'public-inputs.json')
    assert all(filehash(W/('raw/'+k+'/train.parquet'))==public[k]['sha256'] for k in ('gsm','math'))
    qs=qa_rows();head=read(H);h2=read(H2)['rows'];idx=Near()
    for r in h2:idx.put('H2:'+str(r['row']),r['prompt'])
    vrows={r['row']:r['prompt'] for r in head['rows']}
    frames={};rows=[];dropped=[];pins={str(p):v for p,v in PINS.items()}
    def gate(group,rid,q):
        dup=idx.hit(q);idx.put(group+':'+str(rid),q)
        if dup:dropped.append([group,rid,dup])
        return not dup
    # Protect *all* validation and development rows when partitioning; limited cards are pre-authored.
    validV={i for i,q in sorted(vrows.items()) if gate('V',i,q)}
    validB={i for i in sorted(head['excluded_with_text']) if gate('B',i,qs[i])}
    def put(c):
        c['prompt_sha256']=sha(c['orig']);c['judged_prompt']=c.get('aug',c['orig'])
        rows.append(c)
    for i,anchor,key,require,parts,guard in B:
        assert i in validB,(i,'B near duplicate')
        q=qs[i];put(dict(id=f'B-{i}',family='B',orig=q,aug=q+'\n\nAlso include the following information: '+require+' Append a JSON object with the field "'+key+'" containing that explanation as a complete sentence.',anchor=anchor,key=key,parts=parts,guard=guard))
    for i,anchor,entity,require,*parts in V:
        assert i in validV,(i,'V near duplicate')
        q=vrows[i];put(dict(id=f'V-{i}',family='V',orig=q,aug=q+'\n\n'+require,anchor=anchor,entity=entity,parts=parts,guard=parts[0]))
    # Duplicate probes always on original prompts; the judged augmented instructions also remain disjoint.
    for c in rows:
        for other in rows:
            if c is not other:assert norm(c['aug'])!=norm(other['aug'])
    math=pq.read_table(W/'raw/math/train.parquet').to_pylist()
    candidates=[]
    for i,r in enumerate(math):
        q=r['problem'];bx=boxed(r['solution'])
        if not bx or not re.search(r'\b(?:find all|list all|what are all|all (?:possible |real |integer )?(?:values|solutions|roots)|separated by commas)\b',q,re.I):continue
        if re.search(r'ordered pairs?|coordinates?|interval notation|counting multiplicity|with multiplicity|matrix|vertices',q,re.I):continue
        try:gold=elements(bx[-1])
        except (ValueError,ZeroDivisionError):continue
        if len(gold)>=2:candidates.append((i,q,gold))
    for f,items,limit in [('MATH',candidates,8),('A',[(i,r['question'],[str(rational(r['answer'].split('#### ')[-1].replace(',','')))]) for i,r in enumerate(pq.read_table(W/'raw/gsm/train.parquet').to_pylist())],16)]:
        items=sorted(items,key=lambda r:sha('20261122:'+f+':'+str(r[0])))
        chosen=[]
        for i,q,gold in items:
            if gate(f,i,q):chosen.append((i,q,gold))
        frames[f]=dict(parseable_before_dedup=len(items),after_dedup=len(chosen))
        assert len(chosen)>=limit,(f,len(chosen))
        for i,q,gold in chosen[:limit]:put(dict(id=f'{f}-{i}',family=f,orig=q,gold=gold))
    frames['B']=dict(source=len(head['excluded_with_text']),independent=len(validB),authored_cards=len(B))
    frames['V']=dict(source=len(head['rows']),independent=len(validV),authored_cards=len(V))
    assert Counter(r['family'] for r in rows)=={'A':16,'B':16,'MATH':8,'V':8} and len({norm(r['orig']) for r in rows})==48
    rows.sort(key=lambda c:sha('20261122:'+c['id']))
    save('plan.json',dict(protocol=filehash(PR),source_hashes=pins,public=filehash(W/'public-inputs.json'),rows=rows,frames=frames,excluded=dropped,selection='public split: SHA256(20261122:family:row); B/V cards chosen for an independently checkable on-topic facet before generation. Extrapolation for authored cards is conditional.',decode=dict(temperature=1.,top_p=1.,top_k=-1,max_tokens=1024,per_prompt=8,content_split='4 augmented/4 original',math_suffix='Explain your solution. On the last line write Final answer: followed only by the exact number or, if several answers are requested, the complete comma-separated list of values.'),code={p.name:filehash(p) for p in sorted((W/'src').glob('*.py'))}))
    print('48 frozen',frames)
if __name__=='__main__':main()
