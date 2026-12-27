from common import *
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from safetensors.torch import load_file
from tokenizers import Tokenizer
import torch,re
torch.set_num_threads(1)
spec=read(D/'protocol-draft.json'); rev=D.parent/'safety-revision-2/closed-generator-audit'
assert sha(rev/'protocol-supplement.json')==PIN and read(R/'training/kernelcheck/result.json')['route']=='STOP_D0_ZERO_FIT'
excluded=set(read(rev/'exclusions.json')['excluded_direction_ids'])
fit=read(R/'fit-inputs/original.json');old={k for p in fit['replay'] for k in p['keys']};assert len(old)==64
rows=fit['rows']; refs=read(R/'checks/cache-rows.json')
packs={};idx={}
for name in ['witness','bank']:
    p=R/'inputs'/name;sig=read(p/'seal.json')
    assert sig['protocol']==PIN and all(sha(p/f)==v for f,v in sig['hashes'].items())
    idx.update(read(p/'index.json'));packs[name]=[np.memmap(p/'ids.bin','<i4','r'),np.memmap(p/'mask.bin','u1','r')]
assert set(idx)==set(refs) and not set(idx)&excluded
oldq={idx[k]['question_hash'] for k in old}
olds={p['source'] for p in fit['pairs'].values() if set(p['keys'])&old}
frame=[]
for b in fit['blocks']:
    cand=[('H',str(h['position']),[f"{h['position']:04}-{s}" for s in (0,1)],None) for h in b['human'] if h['active']]
    cand +=[('P',i,fit['pairs'][i]['keys'],fit['pairs'][i]['source']) for i in b['program']]
    for stream,i,keys,source in cand:
        q=idx[keys[0]]['question_hash'];assert q==idx[keys[1]]['question_hash']
        if q in oldq or source in olds:continue
        assert not old.intersection(keys) and all(rows[k]['rowfile'] for k in keys)
        length=max(idx[k]['n']+rows[k]['coords']['mark'] for k in keys)
        frame.append(dict(stream=stream,id=stream+i,keys=keys,source=source,question=q,length=length))
seens=set();seenq=set();clean=[]
for p in sorted(frame,key=lambda p:rank('dedup',p['id'])):
    if p['question'] in seenq or p['source'] and p['source'] in seens:continue
    seenq.add(p['question']);seens.add(p['source']);clean.append(p)
def cached_six(k):
    import struct
    with open(rows[k]['rowfile'],'rb') as f:
        n=int.from_bytes(f.read(8),'little');h=json.loads(f.read(n))['row']
        assert h['dtype']=='BF16' and h['shape']==[152064]
        f.seek(8+n+h['data_offsets'][0]+2*15)
        d=(np.frombuffer(f.read(12),'<u2').astype('<u4')<<16).view('<f4').astype('float64')
        return [util(d,t) for t in (1,3)]
def cached_pair(p):
    a,b=map(cached_six,p['keys']);p['cached_g']=[i-j for i,j in zip(a,b)];return p
samples={'cal':[],'witness':[]};bins={}
for domain in ['H','P']:
    subset=sorted([p for p in clean if p['stream']==domain],key=lambda p:(p['length'],rank('length',p['id'])))
    for i,b in enumerate(np.array_split(subset,4)):
        bn=f'{domain}{i+1}';pool=sorted(b,key=lambda p:rank('frame',p['id']))[:100]
        pool.sort(key=lambda p:rank('partition',p['id']));cut=len(pool)//5
        with ThreadPoolExecutor(8) as ex:pool=list(ex.map(cached_pair,pool))
        bins[bn]={'frame_n':len(b),'min_length':b[0]['length'],'max_length':b[-1]['length'],'pool':len(pool),'witness_reserved':cut}
        for stage,pop,n,near in [('cal',pool[cut:],32,4),('witness',pool[:cut],8,1)]:
            pop=pop.copy();out=[]
            for j in [0,1]:
                best=sorted(pop,key=lambda p:(abs(p['cached_g'][j]),rank('near',p['id'])))[:near]
                for z in best:pop.remove(z);out.append(dict(**z,pick=f'near_T{[1,3][j]}'))
            longest=min(pop,key=lambda p:(-p['length'],rank('long',p['id'])));pop.remove(longest);out.append(dict(**longest,pick='longest'))
            out.extend(dict(**z,pick='hash') for z in sorted(pop,key=lambda p:rank('random',p['id']))[:n-len(out)])
            assert len(out)==n
            samples[stage].extend(dict(**z,bin=bn) for z in out)
allpairs=samples['cal']+samples['witness'];keys=[k for p in allpairs for k in p['keys']]
assert len(set(keys))==640 and len({p['question'] for p in allpairs})==320 and not old.intersection(keys)
neg=[min((k for p in samples['witness'] if p['bin']==b for k in p['keys']),key=lambda k:rank('control',k)) for b in bins]
tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
def verify(k):
    r=rows[k];ref=refs[k];meta=idx[k];o,n=meta['offset'],meta['n']
    x,m=[a[o:o+n].tolist() for a in packs[r['package']]];f=Path(r['rowfile']);receipt=read(f.parent/'receipt.json');v=receipt['record']
    online=read(f.parent/'online.json');row=load_file(str(f))['row']
    assert ref['score_sha256']==sha(f) and ref['file_sha256']==sha(f.parent/'receipt.json') and ref['online']==sha(f.parent/'online.json')
    assert obj(v)==receipt['sha256']==ref['receipt']==online['sha256']
    assert v['binding']['key']==k and v['binding']['batch']==1
    assert v['binding']['layout']==meta['layout']==layout(x,m,range(n)) and v['score_row']==native(row)==ref['row_sha256']
    ids=v['ids'];j=next(i for i,t in enumerate(ids) if 15<=t<=20 and re.search(r'Score:\s*\Z',tok.decode(ids[:i],skip_special_tokens=False)))
    assert ids==r['ids'] and j==v['coords']['mark']==r['coords']['mark']==online['coords']['mark'] and ids[j]==int(row.argmax())
    assert j>=2 and ids[j-2:j]==[25,220] if k in neg else True
    assert r['stop']==v['stop']==online['stop'] and obj(ids)==online['token_sha']
    return dict(x=x,m=m,ids=ids,j=j,stop=v['stop'],hash=ref['row_sha256'],ref=str(f),raw_u=metrics(row.float().numpy()),receipt_sha=ref['file_sha256'],physical=meta['layout'],full_binding=layout(x+ids[:j],m+[1]*j,range(n+j)))
with ThreadPoolExecutor(6) as ex:bank=dict(zip(keys,ex.map(verify,keys)))
for p in allpairs:
    u,v=[bank[k]['raw_u'] for k in p['keys']];assert p['cached_g']==[u[i]-v[i] for i in [0,1]]
old_receipts=read(R/'preflight/repeated64.json')
assert set(old_receipts)==old and all(a['equal'] and a['digit_file'] and a['original']==a['repeat']==refs[k]['receipt'] for k,a in old_receipts.items())
for stage,items in samples.items():
    write(D/'checks'/f'{stage}-pairs.json',items)
    write(D/'checks'/f'{stage}-inputs.json',{k:bank[k] for p in items for k in p['keys']})
write(D/'checks/negative-keys.json',neg)
write(D/'checks/sampling.json',dict(bins=bins,unique_questions=320,old_shared_directions=0,old_shared_questions=0,prior_hard64=sha(R/'preflight/repeated64.json'),frozen_input_hashes={str(p):sha(p) for p in [R/'fit-inputs/original.json',R/'checks/cache-rows.json',rev/'exclusions.json',R/'training/kernelcheck/result.json']}))
write(D/'selection-seal.json',dict(utc=utc(),protocol=sha(D/'protocol-draft.json'),files={p.name:sha(p) for p in sorted((D/'checks').glob('*.json'))},code={p.name:sha(p) for p in [D/'src/prepare.py',D/'src/common.py']}))
