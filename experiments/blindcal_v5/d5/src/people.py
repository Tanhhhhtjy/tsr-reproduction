"""D5 reuses the signed human slice only. All procedural data are new and purged."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from provision import *
def build():
    clear_devices()
    past=D.parent/'d4'
    pin0=hashfile(past/'protocol.json')
    assert pin0=='3306a1fe2869718506a82e9c4ee5cac36344621fe0f7095b6b69a85a60e5c93a'
    doc=read(past/'protocol.json')
    d2=D.parent/'d2'
    assert hashfile(d2/'protocol.json')=='de216fcd77fb28067805c9efdffda7954426449dcf323f8877975a46dc008d80'
    hp2=read(d2/'protocol.json')['inputs']
    for key in ('witness-human','discard-human','general','dialogue-rows'):
        f='private/'+key+'.json'
        parent,pins=(d2,hp2)if key.endswith('human')else (past,doc['inputs'])
        assert hashfile(parent/f)==pins[f]
        put(D/f,(parent/f).read_bytes(),True)
    for key in ('PERMANENT_EXCLUSIONS.json','checks/people.json'):
        assert hashfile(past/key)==doc['inputs'][key]
    p=read(past/'PERMANENT_EXCLUSIONS.json')
    assert hashfile(d2/'checks/people.json')==hp2['checks/people.json']
    history=read(d2/'checks/people.json')
    assert hashfile(d2/'PERMANENT_EXCLUSIONS.json')==history['exclusion']
    mixed_prior=read(d2/'PERMANENT_EXCLUSIONS.json')
    assert hashfile(FIT/'private/human-eligible.json')==history['screen']
    cleared=read(FIT/'private/human-eligible.json')
    excluded=set(read(FIT/'private/safety-quarantine.json'))|set(read(FIT/'private/final-screen.json')['quarantine'])
    hs2={x['position']:x for k,x in cleared.items() if x['corpus']=='HS2' and k not in excluded}
    reviewed=read(D1/'private/human-bank.json')
    assert read(past/'checks/people.json')['screen']==hashfile(D1/'private/human-bank.json')
    assert history['prior_safety']==hashfile(SC/'schedule-mask.json')
    mask,z,safe=supply()
    witnesses,updates,dialogues=[read(PRIV/(x+'.json')) for x in ('witness-human','discard-human','dialogue-rows')]
    assert (len(witnesses),len(updates),len(dialogues))==(16,48,24)
    assert set(dialogues)==set(read(PRIV/'general.json'))
    people={**witnesses,**updates,**dialogues}
    assert len(people)==88==len({x['position']for x in people.values()})
    assert {a['position']for a in [*witnesses.values(),*updates.values()]}<=set(mixed_prior['human_positions'])
    assert {a['position']for a in dialogues.values()}<=set(p['human_positions'])
    bank={r['position']:r for r in reviewed.values()}
    for r in people.values():
        i=r['position']
        assert i in safe and r['question_sha']==th(r['question'])==z[i]['question']
        assert [th(s) for s in r['candidates']]==r['target_hashes']==z[i]['targets']
        assert all(r[k]==(bank if i in p['human_positions']else hs2)[i][k]for k in ('winner','candidates','question'))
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
    assert len(allpast['normalized_text_sha256'])==1487
    assert all(set(p[k])<=set(allpast[k]) for k in p if isinstance(p[k],list))
    allpast.update(disposition='Permanently exclude D0..D5 in full including the reused D2 human slices.',
        predecessor={'sha256':hashfile(past/'PERMANENT_EXCLUSIONS.json'),'file':'d4/PERMANENT_EXCLUSIONS.json','normalized_n':1103},
        d5_new_program=add, d2_reused_human=dict(mixed=16,update=48,sha=history['exclusion'],
            normalized_text_sha256=sorted(set().union(*(urls(t)for t in [*updates.values(),*witnesses.values()]))),
            positions=sorted(r['position']for r in [*updates.values(),*witnesses.values()])),
        transitive_exclusions={k:hashfile(D.parent/k/'PERMANENT_EXCLUSIONS.json')for k in ['d0','d1','d2','d3','d4']})
    assert set(allpast['d2_reused_human']['normalized_text_sha256'])<=set(mixed_prior['normalized_text_sha256'])
    write(D/'PERMANENT_EXCLUSIONS.json',allpast)
    report={**history,'normalized_unique':1487,'prior_normalized':1103,'new_program_texts':384,'new_program_views':192,
           'same_human_partition':True,'program_prior_overlap':0,'no_prior_overlap':not bool(hashes&ban),
           'prior_exclusion':hashfile(past/'PERMANENT_EXCLUSIONS.json'),'human_partition_from':hashfile(d2/'protocol.json'),'dialogue_partition_from':pin0,
           'exclusion':hashfile(D/'PERMANENT_EXCLUSIONS.json')}
    write(D/'checks/people.json',report)
    print('D4 1103 + D5 384 distinct digests; no reused procedural items. Human slice byte-identical.')
if __name__=='__main__':build()
