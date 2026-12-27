"""Bind existing files after sampling. Only metadata and byte hashes are emitted."""
from common import *
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import numpy as np
def run():
    decision=rd(EL/'result.json');binding=rd(P/'drift-diagnosis/cache-audit.json')
    must(decision['passed'] and decision['protocol']==PIN==binding['pin'])
    must(decision['files']==binding['files'])
    for n,expect in binding['files'].items():must(digest(EL/(n+'.json'))==expect)
    selected=rd(OUT/'inputs/sample.json');layout=frozen(P/'inputs/train-layouts.json')
    monitor={k['key']+'/'+o for k in selected for o in ('AB','BA')}
    must(len(monitor)==128)
    loc=rd(EL/'locations.json')
    indexes={s:rd(RUN/'inputs'/s/'index.json') for s in ['first','rest']}
    audits={s:rd(V/(s+'-rows.json')) for s in indexes}
    for s in indexes:
        must(set(audits[s])==set(indexes[s]))
        must(rd(V/(s+'-audit.json'))['index_sha'] in (digest(RUN/'inputs'/s/'index.json'),digest(V/(s+'-rows.json'))))
    must(len(loc)==11850 and set(loc)=={k+'/'+o for k in layout for o in ('AB','BA')})
    def verify(k):
        key,order=k.rsplit('/',1);bank=loc[k]['bank'];meta=loc[k]['ref']
        must(meta==indexes[bank][k] and meta['layout']==layout[key]['layout'][int(order=='BA')])
        ticket=RUN/'raw'/bank/h(k.encode())/'receipt.json';row=ticket.with_name('logits.safetensors')
        inp=RUN/'inputs'/bank/meta['data'];rh=audits[bank][k]['sha']
        must(digest(ticket)==rh and digest(inp)==meta['sha'])
        # Do not inspect any baseline scores or generated text.
        rec=rd(ticket);scores_sha=rec['logits_sha']
        must(rec['key']==k and rec['packed']['data']['binding']['protocol']==PIN)
        must(rec['packed']['data']['binding']['physical_sha']==meta['layout'] and digest(row)==scores_sha)
        if k in monitor:
            with np.load(inp,allow_pickle=False) as z:x,m=z['x'],z['m']
            must(len(x)==len(m)==meta['n']==layout[key]['physical'] and set(m)<={0,1} and m[-1]==1)
            must(len(x)+224<=8192 and h(x.astype('<i4').tobytes()+bytes(m)+np.arange(len(x),dtype='<i4').tobytes())==meta['layout'])
        return dict(key=k,kind=layout[key]['kind'],bank=bank,physical=meta['n'],layout=meta['layout'],
             input=rel(inp),input_sha=meta['sha'],receipt=rel(ticket),receipt_sha=rh,logits=rel(row),logits_sha=scores_sha)
    with ThreadPoolExecutor(5) as pool:
        cache=list(pool.map(verify,sorted(loc)))
    bank=S/'anchors/teacher';idx=bank/'index.json'
    must(digest(idx)==rd(S/'anchors/result.json')['teacher_index']==binding['teacher_index'])
    anchors=rd(idx);teachers=[]
    for k,y in sorted(anchors.items()):
        f=bank/(h(k.encode())+'.safetensors')
        must(digest(f)==y['sha'] and y['kl']==0 and y['perturb']>0)
        teachers.append(dict(key=k,file=rel(f),sha=y['sha'],stream=y['stream'],rows=y['n']))
    must(Counter(r['stream'] for r in teachers)=={'open_kl':96,'program_kl':48,'dialogue':24})
    immutable('inputs/cache-manifest.jsonl',''.join(map(line,cache)).encode())
    seal('inputs/teacher-manifest.json',teachers)
    select={r['key']:{f:r[f] for f in ('input','input_sha','layout','physical')} for r in cache if r['key'] in monitor}
    must(set(select)==monitor and len({v['input'] for v in select.values()})==128)
    seal('inputs/live-index.json',select)
    seal('checks/cache.json',dict(source=PIN,files_per_cache_entry=3,all_entries_verified=len(cache),
        counts=Counter(x['kind'] for x in cache),bank_counts=Counter(x['bank'] for x in cache),teacher_files_verified=len(teachers),
        teacher_index_sha=digest(idx),blobs=decision['files'],inputs_rebuilt_from_NPZ=len(select),max_physical_plus_cap=max(y['physical'] for y in select.values())+224,
        mask_rope_data_sha='int32 little-endian IDs || uint8 mask || int32 little-endian arange(n)',
        use='Only physical inputs for new live generation. Archived outputs remain BT/KL provenance.'))
    print('cache OK',len(cache),'directions',len(teachers),'teachers',len(select),'fresh physical bindings')
if __name__=='__main__':run()
