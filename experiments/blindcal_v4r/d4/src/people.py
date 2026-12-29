"""D4 reuses the signed human slice only. All procedural data are new and purged."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from provision import *
def build():
    clear_devices()
    past=D.parent/'d3'
    pin0=hashfile(past/'protocol.json')
    assert pin0=='1aeb8dcae9fef06bae23a23a10117d2817bb2edb29f70a66e54236763d2c1963'
    doc=read(past/'protocol.json')
    for key in ('witness-human','discard-human','general','dialogue-rows'):
        f='private/'+key+'.json'
        assert hashfile(past/f)==doc['inputs'][f]
        put(D/f,(past/f).read_bytes(),True)
    for key in ('PERMANENT_EXCLUSIONS.json','checks/people.json'):
        assert hashfile(past/key)==doc['inputs'][key]
    p=read(past/'PERMANENT_EXCLUSIONS.json')
    history=read(past/'checks/people.json')
    reviewed=read(D1/'private/human-bank.json')
    assert history['screen']==hashfile(D1/'private/human-bank.json')
    assert history['prior_safety']==hashfile(SC/'schedule-mask.json')
    mask,z,safe=supply()
    witnesses,updates,dialogues=[read(PRIV/(x+'.json')) for x in ('witness-human','discard-human','dialogue-rows')]
    assert (len(witnesses),len(updates),len(dialogues))==(16,48,24)
    assert set(dialogues)==set(read(PRIV/'general.json'))
    people={**witnesses,**updates,**dialogues}
    assert len(people)==88 and sorted(r['position']for r in people.values())==p['human_positions']
    bank={r['position']:r for r in reviewed.values()}
    for r in people.values():
        i=r['position']
        assert i in safe and r['question_sha']==th(r['question'])==z[i]['question']
        assert [th(s) for s in r['candidates']]==r['target_hashes']==z[i]['targets']
        assert all(r[k]==bank[i][k]for k in ('winner','candidates','question'))
    assert all(x.casefold() in r['question'].casefold() for r in witnesses.values() for x in r['verbatim'])
    ban,roots,sigs,_=registry()
    w=read(PRIV/'witness-program.json')
    m=read(PRIV/'discard-program.json')
    both={**w,**m}
    assert len(both)==192 and len({x['source']for x in both.values()})==96
    hashes=set().union(*(urls(t)for t in both.values()))
    assert len(hashes)==384 and not hashes&ban
    assert not roots&{z['root']for z in both.values()} and not roots&{z['source']for z in both.values()}
    assert not sigs&{th(t)for x in both.values()for t in (x['question'],*x['candidates'])}
    add=dict(program_roots=sorted({r['root']for r in both.values()}),program_views=sorted(both),
        program_sources=sorted({r['source'] for r in both.values()}),exact_questions=sorted(th(x['question']) for x in both.values()),
        normalized_text_sha256=sorted(hashes))
    allpast=dict(p)
    for k,added in add.items():
        assert len(set(added))==len(added) and not set(added)&set(p[k])
        allpast[k]=sorted(p[k]+added)
    assert len(allpast['normalized_text_sha256'])==1103
    assert all(set(p[k])<=set(allpast[k]) for k in p if isinstance(p[k],list))
    allpast.update(disposition='Permanently exclude D3 and D4 in full including the reused D3 human slices.',
        predecessor={'sha256':hashfile(past/'PERMANENT_EXCLUSIONS.json'),'file':'d3/PERMANENT_EXCLUSIONS.json','normalized_n':719},
        d4_new_program=add)
    write(D/'PERMANENT_EXCLUSIONS.json',allpast)
    report={**history,'normalized_unique':1103,'prior_normalized':719,'new_program_texts':384,'new_program_views':192,
           'same_human_partition':True,'program_prior_overlap':0,'no_prior_overlap':not bool(hashes&ban),
           'prior_exclusion':hashfile(past/'PERMANENT_EXCLUSIONS.json'),'human_partition_from':pin0,
           'exclusion':hashfile(D/'PERMANENT_EXCLUSIONS.json')}
    write(D/'checks/people.json',report)
    print('D3 719 + D4 384 distinct digests; no reused procedural items. Human slice byte-identical.')
if __name__=='__main__':build()
