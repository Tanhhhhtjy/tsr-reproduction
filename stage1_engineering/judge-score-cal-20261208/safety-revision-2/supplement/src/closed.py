"""Machine-only matcher. Only inspected file for new closed inputs is the unlabeled direction file.
Only opaque digests, public template identifiers, counts and boolean flags can leave this program.
"""
from base import *
import re,collections,itertools
def skeleton(text,labels):
    choices=[r'[0-9]+']+[r'\b'+re.escape(x)+r'\b' for x in sorted(labels)]
    cur=0;form=[];rx=re.compile('|'.join(choices))
    for m in rx.finditer(text):
        form.extend([['literal',text[cur:m.start()]],['slot','integer' if m.group().isascii() and m.group().isdigit() else 'declared_label']]);cur=m.end()
    form.append(['literal',text[cur:]])
    return form
def pattern(form,words):
    # Slot widths are free only inside the published type. Never normalize or drop literal text.
    bank='(?:'+'|'.join(map(re.escape,sorted(words)))+')'
    return re.compile(''.join(re.escape(v) if typ=='literal' else (r'[0-9]+' if v=='integer' else r'\b'+bank+r'\b') for typ,v in form))
def main():
    check_parent()
    uf=V/'data/blind-directions.json'
    assert sha(uf)==get(BASE/'safety-revision/protocol-revised.json')['input_pins'][str(uf.relative_to(ROOT))]
    inv=get(V2/'private/inventory.json');ex=get(V2/'exclusions.json')
    keep=get(V2/'joined/all-reviewed.json');refs=get(V2/'checks/program-template-instances.json');sources=get(V/'data/train-sources.json')
    registry=set(get(V/'checks/training-data.json')['label_BPE']);lookup=collections.defaultdict(list);all_lookup=collections.defaultdict(list);compiled={}
    for src in sources:
        labels={r['value'] for r in src['rows'] if str(r['value']).isalpha()};assert labels<=registry
        for r in src['rows']:
            unit='program/'+r['id'];s=[skeleton(t,labels) for t in [r['question'],*r['slots']]]
            tid=digest([src['family'],src['style'],s]);assert refs[unit]['template']==tid
            if tid not in compiled:compiled[tid]=tuple(pattern(x,registry) for x in s)
            qid=digest(s[0])
            if tid not in all_lookup[qid]:all_lookup[qid].append(tid)
            if keep.get(unit)=='KEEP' and unit not in ex['excluded_units'] and tid not in lookup[qid]:lookup[qid].append(tid)
    dirrows=get(uf);assert len(dirrows)==768 and all(set(x)=={'key','question','target'} for x in dirrows)
    rows={x['key']:x for x in dirrows};sealed={k:u for k,u in inv.items() if k.startswith('sealed/')}
    denied=set(ex['sealed_machine_only']);assert len(denied)==137 and set(sealed)&set(ex['excluded_units'])==denied
    matches=[];available=set(sealed)-denied;source_groups=collections.defaultdict(list);loose=0;dirs_ok=0
    for uid,u in sorted(sealed.items()):
        pair=[rows[key] for key in u['keys']]
        assert all(th(r['question'])==u['question'] for r in pair) and [th(r['target']) for r in pair]==u['targets']
        key=tuple(sorted(u['targets']));assert len(set(key))==2
        source_groups[key].append(uid)
        if uid not in denied:continue
        q=pair[0]['question'];ts=[r['target'] for r in pair];ok=[set(),set()];both=set()
        qhits=0;loose_ok=False
        for qid,tids in all_lookup.items():
            if not compiled[tids[0]][0].fullmatch(q):continue
            qhits+=1
            for tid in tids:
                _,a,b=compiled[tid];fit=[[bool(x.fullmatch(t)) for x in (a,b)] for t in ts]
                same=(fit[0][0] and fit[1][1]) or (fit[0][1] and fit[1][0]);loose_ok|=same
                if tid not in lookup[qid]:continue
                for i in (0,1):
                    if any(fit[i]):ok[i].add(tid)
                if same:both.add(tid)
        # Candidate slots are unordered for safety; the order of words inside every string is fixed.
        if both:available.add(uid)
        loose+=loose_ok;dirs_ok+=sum(bool(x) for x in ok)
        matches.append(dict(unit=uid,question_structure_matches=qhits,directions=[dict(key=u['keys'][i],matched_template_ids=sorted(ok[i])) for i in (0,1)],joint_template_ids=sorted(both),released=bool(both)))
    assert len(source_groups)==192 and all(len(us)==2 for us in source_groups.values())
    coverage=collections.Counter(sum(u in available for u in g) for g in source_groups.values());active={k for u in available for k in sealed[u]['keys']}
    write('checks/closed-matches.json',matches)
    write('checks/closed.json',dict(initial_flagged_variants=len(denied),initial_flagged_directions=2*len(denied),n_individually_isomorphic=dirs_ok,n_jointly_isomorphic=len(available&denied),
        complete_sources=coverage[2],partial_sources=coverage[1],unavailable_sources=coverage[0],available_variants=len(available),available_directions=len(active),directions_in_complete_sources=4*coverage[2],
        broad_all_training_templates_upper=loose,retained_variants=sorted(available&denied),remaining_quarantine=sorted(denied-available),available_direction_keys=sorted(active),
        tested_training_templates=len(compiled),direct_keep_templates=len({t for v in lookup.values() for t in v}),sources_grouping='unordered pair of distinct opaque candidate hashes; two variants per group, 192 groups; archived generation asserts identical slots across variants. No truth or labeled source mapping opened.',
        inspected_held_files=pins([uf]),closed_text_emitted=False,held_labels_read=False,match_receipt_sha256=sha(OUT/'checks/closed-matches.json')))
if __name__=='__main__':main()
