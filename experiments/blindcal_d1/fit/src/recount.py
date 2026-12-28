"""CPU verification of votes, content and seals independent of quota assignment."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import gzip,math,re
import human,layout,coordinates,human_source,safety,dedup
def recount():
    hidden_cpu()
    meta=read(CHECK/'people.json')
    a=check_frozen(HROOT/'people.json',meta['sha256'])
    ss2={r['position']:r for r in a.values()if r['corpus']=='HS2'}
    ss3={r['position']:r for r in a.values()if r['corpus']=='HS3'}
    assert tuple(map(len,(a,ss2,ss3)))==(1536,1152,384)
    excluded=human_source.reserved()
    meta1,labels,allowed=human.supply()
    hs2={f"{x['position']:04d}":x['winner_slot']for u in meta1 for x in u['human']if x['safety_allowed']}
    forbidden,hs2hash=dedup.registry()
    src2=[read(PC/'run/inputs'/n/'index.json') for n in ('first','rest')]
    for idx,r in ss2.items():
        assert idx in allowed and r['winner']==hs2[idx]in (0,1)
        assert list(map(th,topic(r)))==[labels[idx]['question'],*labels[idx]['targets']]
        assert [v[idx+'/AB']['sha']for v in src2 if idx+'/AB' in v]==[r['origin_sha']]
    # Re-extract only the 384 authorized English rows of train. Never load a dataset script.
    lock=check_frozen(HS3/'metadata/lock.json',human_source.pinned['metadata/lock.json'])
    assert hashfile(raw_h3())==lock['files']['preference']['sha256']
    counted=0
    with gzip.open(raw_h3(),'rb')as g:
        for n,s in enumerate(g):
            if n not in ss3:continue
            v=json.loads(s)
            seq=v['context'];g0=ss3[n];d=v['overall_preference']
            assert d and g0['winner']==(1 if d>0 else 0)and abs(d)==g0['strength']
            assert v['language']=='english'and g0['origin_sha']==sha(s)
            assert [x['role'] for x in seq]==['user','assistant']*(len(seq)//2)+['user']
            prev=''.join(('<extra_id_1>'+('Assistant'if i%2 else 'User')+'\n'if i else '')+x['content']for i,x in enumerate(seq))
            assert [prev,v['response1'],v['response2']]==topic(g0)
            assert not hs2hash.intersection(map(th,topic(g0)))
            assert g0['key']==idh([seq,v['response1'],v['response2']])
            counted+=1
    assert counted==384
    pol,hashes=safety.rules()
    assert read(CHECK/'screen.json')['static_policy']==hashes
    from release import SCREENS
    from collections import defaultdict
    members=defaultdict(set);counts=Counter()
    pck=read(HROOT/'program.json')
    assert idh(pck)==read(D/'checks/program-splits.json')['reservations']['fit']
    for r in pck.values():
        excluded.update(th(norm(t))for t in topic(r))
    masks=[read(HROOT/f)for f in ['safety-quarantine.json','final-screen.json']]
    assert not (set(masks[0]) | set(masks[1]['quarantine']))&set(a)
    for k,z in a.items():
        text=topic(z)
        assert not forbidden.intersection(map(th,text))
        assert not set([th(t)for t in userq(z['question'])]+[th(norm(t))for t in text[1:]])&excluded
        assert z['target_hashes']==list(map(th,text[1:]))and z['question_sha']==th(text[0])
        for v in userq(text[0])+list(map(norm,text[1:])):members[v].add(k)
        f=safety.safe_norm(' '.join(text))
        assert not any(re.search(p,f) for p in SCREENS.values())
        if z['corpus']=='HS3':assert human_source.clean_pair(z,True) and not safety.hits(pol,text)
        a0,b0=map(len,z['candidates'][::1-2*z['winner']])
        assert a0!=b0
        ix=sum(abs(a0-b0)>v for v in (50,150,400,900))
        counts[z['corpus'],ix,a0>b0]+=1
    assert len(counts)==20 and all(n==counts[s,b,not w] for (s,b,w),n in counts.items())
    assert all(len(z)==1 for z in members.values())
    docs=list(members);cross,_=dedup.near(docs,[True]*len(docs))
    assert all(members[docs[i]]==members[docs[j]]for i,j,*_ in cross)
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    pins={};note=ui.enc('Focus: retain 12 words')
    lengths=[]
    for k,r in a.items():
        q=r['question'];x,m,s=ui.question(q)
        assert len(x)==r['blind_input'] and ui.decode(x)==coordinates.plain_chat(layout.PROMPTS['Q'],q) and len(x)+256<=4096
        pairs=[]
        for c,d in [r['candidates'],r['candidates'][::-1]]:
            u,v,w=ui.review(q,note,c,d)
            sha0=layout.signature(u,v)
            assert len(u)==r['pair_input']and len(u)+224<=4096
            coordinates.check_B(ui,dict(ids=u,mask=v,slots=w,sha=sha0,ref_digest=idh(note),seed=None),q,note,c,d)
            pairs.append(sha0)
            lengths.append(len(u))
        assert pairs[0]!=pairs[1]
        pins[k]=[layout.signature(x,m),*pairs]
    assert len(set(t for vs in pins.values()for t in vs))==3*1536
    out=dict(ok=True,hs2_exact_plus_winner=1152,hs3_exact_plus_winner=384,original_rows=1536,
             prompts_and_answers=len(members),overlaps=0,duplicate_components=0,near_inside_pairs=len(cross),near_between_pairs=0,
             length_strata=10,short_wins=sum(n for k,n in counts.items()if not k[2]),long_wins=sum(n for k,n in counts.items()if k[2]),
             maximum_input_plus_224=max(lengths)+224,pair_layouts=len(lengths),layout_hash=idh(pins),blind_layouts=len(a),
             train_people=meta['sha256'],paired_variants=hashfile(HROOT/'program.json'),proof_script=hashfile(Path(__file__)),
             domain="Assembled train, prior protected digests, D0/D1 fences and existing HS3 signed decontamination. No new cross-reads of sealed panels.")
    write(CHECK/'recount.json',out)
    print(compact(out))
if __name__=='__main__':recount()
