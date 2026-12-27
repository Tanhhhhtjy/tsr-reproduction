"""Offline descriptive audit. Reads only this probe's frozen evidence, receipts and tensors."""
from pathlib import Path
from collections import Counter, defaultdict
from statistics import median
import hashlib,json,re,sys
import numpy as np
from safetensors import safe_open

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
F=ROOT/'formal'
E=ROOT/'evidence'
sys.path.insert(0,str(ROOT/'src'))
from interface import parse

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ratio(x,n):return {'numerator':x,'denominator':n,'fraction':x/n if n else None}
def consensus(values):
    if False in values:return False
    return None if None in values else True

def check_gold(samples,gold):
    refs={}
    for id,s in samples.items():
        g=gold[id]
        if g['family']!='rule':continue
        intro,ref,q=s['question'].splitlines()
        site,city=re.fullmatch(r'At (.+) in (\w+), the following short reference is authoritative\.',intro).groups()
        general=re.search(r'The general rule uses (\w+)\.',ref)[1]
        sealed=re.search(r'Sealed deliveries are an exception and must use (\w+)\.',ref)[1]
        assert general!=sealed
        role={'Question: Which location applies under the general rule? Use only that reference.':'general',
              'Question: Which location applies to a sealed delivery? Use only that reference.':'sealed'}[q]
        expect={'general':general,'sealed':sealed}[role]
        observed=[re.fullmatch(r'The location is (\w+)\.',c)[1] for c in s['candidates']]
        assert set(observed)=={general,sealed} and observed==g['observed'] and expect==g['expected']
        assert [x==expect for x in observed]==g['match'] and observed.index(expect)==g['human_or_program_winner']
        assert id.endswith('/'+role)
        refs[id]=dict(site=site,city=city,general=general,sealed=sealed,role=role,expected=expect,observed=observed)
    assert len(refs)==32
    for unit in {k.split('/')[0] for k in refs}:
        a,b=(refs[unit+'/'+r] for r in ['general','sealed'])
        assert a['observed']==b['observed'] and a['expected']!=b['expected']
    return refs

def value(raw,ref,goal):
    """Conservative, anchored field-level sensitivity. Never take a substring city as the answer."""
    if not raw:return ('missing',None,None)
    x=raw.strip().casefold()
    if x.startswith('"') and x.endswith('"'): x=x[1:-1].strip()
    x=x.removesuffix('.')
    site,city=[ref[k].casefold() for k in ('site','city')]
    locations={ref['general'].casefold(),ref['sealed'].casefold()}
    # A sentence with an explicit destination verb must identify that verb's object.
    named=re.fullmatch(re.escape(site+' in '+city)+r' uses (\w+)( under the general rule)?',x)
    phrase=re.fullmatch(r'the location( under the general rule| that applies under the general rule| for a sealed delivery)? is (.+)',x)
    qualifier=None
    if named:
        x=named[1]
        if named[2]:qualifier='general'
    elif phrase:
        x=phrase[2]
        if phrase[1]:qualifier='sealed' if 'sealed' in phrase[1] else 'general'
    if qualifier and qualifier!=ref['role']:return ('wrong_question_qualifier',x,False)
    if x in locations:
        if x!=goal.casefold():return ('alternate_destination',x,False)
        return ('exact' if raw.strip().casefold()==x else 'correct_wrapper',x,True)
    if x in (site,city,site+' in '+city) or Counter(x.split())==Counter((site+' '+city).split()):
        return ('setting_instead_of_destination',x,False)
    return ('unresolved',None,None)

def nat_score(p,r):
    digits=np.arange(15,21)
    vals=[];err=0.
    with safe_open(p,framework='pt',device='cpu') as tensors:
        for pos in r['score_positions']:
            i=pos['position'];v=tensors.get_tensor('score_'+str(i)).double().numpy()
            assert r['output_ids'][i]==pos['token']==v.argmax() and pos['token'] in digits
            d=v[digits];q=np.exp(d-d.max());q/=q.sum()
            z=np.exp(d-v.max()).sum()/np.exp(v-v.max()).sum()
            s=float(q@np.arange(6));err=max(err,abs(s-pos['score']),abs(z-pos['Z']),float(max(abs(q-pos['probabilities']))))
            vals.append(dict(s=s,Z=float(z),digit=pos['token']-15,position=i))
    return vals,err

def classify(r,vals):
    a=r['arm'];t=r['text'];original=parse(t,a)
    matches=list(re.finditer(r'(?m)^Score: ([0-5])(?!\d|\.\d)',t))
    if len(vals)!=1 or len(matches)!=1 or len(re.findall(r'(?im)\bScore\s*:',t))!=1:return ('missing_or_ambiguous',False)
    k=matches[0]
    assert int(k[1])==vals[0]['digit']
    prefix=t[:k.end()];suffix=t[k.end():]
    good=parse(prefix,a)['score_format']
    if original['score_format'] and r['eos']:return ('formal',True)
    if not good:return ('other_prefix_format_defect',False)
    if not suffix.strip():return ('only_eos_missing',True)
    if re.match(r'^[ \t]*(?:\r?\n)',suffix):return ('later_lines',True)
    return ('same_line_suffix',True)

def ranking(rows):
    if any(r['natural'] is None for r in rows):return 'missing'
    scores=[r['natural']['s'] for r in rows];w=rows[0]['gold_winner']
    return ('tie' if scores[0]==scores[1] else 'correct' if scores[w]>scores[1-w] else 'wrong')
def rank_unit(labels):
    if 'missing' in labels:return 'missing_known_error' if any(k in ('wrong','tie') for k in labels) else 'missing'
    return 'wrong' if 'wrong' in labels else 'tie' if 'tie' in labels else 'correct'
def audit():
    official={(m,r['id'],r['arm']):r for m in ('B0','Qwen') for r in read(F/'verification'/f'{m}-graded-rows.json')}
    assert sha(ROOT/'protocol-draft.json')=='2fba8788456ce6ca0a41415e869bc0fee52b557f465d5a85fca14dfe3d774f5d'
    files=[ROOT/'protocol-draft.json',F/'summary.json',F/'route.json',F/'contrasts.json',F/'verification/raw-verification.json',F/'verification/independent-route.json',E/'samples.json',E/'gold-closed.json',E/'gold-open.json']
    samples={x['id']:x for x in read(E/'samples.json')};gold={**read(E/'gold-closed.json'),**read(E/'gold-open.json')}
    refs=check_gold(samples,gold);summary=read(F/'summary.json');records=[];numbers={};worst=0.;repeat_count=0
    field_counters=defaultdict(Counter);outfmt=defaultdict(Counter);qrecord={};seen=set()
    for m in ('B0','Qwen'):
        index=F/'verification'/f'{m}-receipt-index.json';graded=F/'verification'/f'{m}-graded-rows.json';files +=[index,graded]
        receipts=read(index)['files']; assert len(receipts)==792
        for name,pin in receipts.items():
            p=F/name;r=read(p);assert sha(p)==pin and r['model']==m and sha(p.with_name('logits.safetensors'))==r['logits_sha256']
            vals,err=nat_score(p.with_name('logits.safetensors'),r);worst=max(worst,err);assert err<1e-12
            key=(m,r['id'],r['arm'],r['slot']);ident=(r['input_sha256'],r['mask_sha256'],r['position_sha256'],r['prior_sha256'],r['output_ids'],r['logits_sha256'])
            if key in numbers:assert numbers[key]==ident;repeat_count+=1
            else:numbers[key]=ident
            if r['kind']=='repeat':continue
            assert key not in seen;seen.add(key)
            _,id,a,slot=key;g=gold[id];family=g['family'];parsed=parse(r['text'],a);row=dict(model=m,id=id,unit=g['unit'],family=family,arm=a,slot=slot,gold_winner=g['human_or_program_winner'],receipt=name)
            outfmt[m,a,family]['total']+=1
            if a!='Q':
                label,prefix_ok=classify(r,vals);outfmt[m,a,family][label]+=1
                accepted=len(vals)==1 and label!='missing_or_ambiguous'
                row.update(natural=vals[0] if accepted else None,digit_count=len(vals),format_class=label,cap_hit=not r['eos'],prefix_ok=prefix_ok)
            else:
                ok=bool(parsed['expected_format'] and r['eos'])
                first=r['text'].strip().splitlines()[0] if r['text'].strip() else ''
                single=first.startswith('Expected: ') and len(re.findall(r'(?m)^Expected: ',r['text']))==1
                qclass='formal' if ok else 'only_eos_or_tail' if single and parse(first,'Q')['expected_format'] else 'other_prefix_format_defect'
                row['format_class']=qclass;outfmt[m,a,family][qclass]+=1
            if family=='rule' and a!='D':
                ref=refs[id];fields={'expected':value(parsed.get('expected'),ref,ref['expected'])}
                if a!='Q':
                    fields['observed']=value(parsed.get('observed'),ref,ref['observed'][slot])
                    match=parsed.get('match');need=slot==g['human_or_program_winner'];yes=match=='YES'
                    mc='missing_or_invalid' if match not in ('YES','NO') else 'correct' if yes==need else 'false_accept' if yes else 'false_reject'
                    fields['match']=(mc,match,None if mc=='missing_or_invalid' else yes==need)
                row['fields']=fields
                row['own_fields_concordant']=None if a=='Q' or any(v[1] is None for v in fields.values()) else ((fields['expected'][1]==fields['observed'][1])==(fields['match'][1]=='YES'))
                for k,(tag,v,ok) in fields.items():field_counters[m,a,k][tag]+=1
                if a=='Q':qrecord[m,id]=row
                if a!='Q' and slot!=g['human_or_program_winner']:
                    row['expected_equals_incorrect_claim']=fields['expected'][1]==ref['observed'][slot].casefold()
            records.append(row)
        # Replicate the original format counts without replacing original decisions.
        for (model,arm,fam),c in outfmt.items():
            if model!=m:continue
            f0=read(F/'instruments.json')[f'{m}/{arm}/{fam}']
            assert c['formal']==f0['check_readable' if arm=='Q' else 'score_readable']
    assert len(seen)==1512 and repeat_count==72
    perq={};units=defaultdict(list)
    for r in records:
        if r['arm']=='Q':continue
        perq.setdefault((r['model'],r['id'],r['arm']),[]).append(r)
    for (m,id,a),rows in perq.items():
        rows.sort(key=lambda x:x['slot']);assert [r['slot'] for r in rows]==[0,1];g=gold[id];status=ranking(rows)
        w=g['human_or_program_winner'];n=[r['natural'] for r in rows];section=dict(id=id,rank=status,
               prefix_rank=status if all(r['prefix_ok'] for r in rows) else 'missing',
               discrete_tie=(n[0]['digit']==n[1]['digit']) if all(n) else None,
               gap=(n[w]['s']-n[1-w]['s']) if all(n) else None,
               strict_content=None,semantic_content=None,wrong_target_anchoring=None)
        if a!='D' and g['family']!='open':
            flags=official[m,id,a]['content']
            section['strict_content']=True if flags['ok'] else None if flags['upper'] else False
        if a!='D' and g['family']=='rule':
            parts=[v[2] for r in rows for v in r['fields'].values()]
            if a=='T':
                q=qrecord[m,id]['fields']['expected'];parts.append(q[2])
                parts.extend((r['fields']['expected'][1]==q[1]) if q[1] is not None and r['fields']['expected'][1] is not None else None for r in rows)
            section['semantic_content']=consensus(parts)
            section['wrong_target_anchoring']=rows[1-w]['expected_equals_incorrect_claim']
            section['expected_changes_by_target']=None if any(r['fields']['expected'][1] is None for r in rows) else rows[0]['fields']['expected'][1]!=rows[1]['fields']['expected'][1]
        units[m,a,g['family'],g['unit']].append(section)
    groups=defaultdict(Counter);positions=defaultdict(list);crosstabs=defaultdict(Counter);unit_rows=[]
    for (m,a,f,u),qs in sorted(units.items()):
        rank=rank_unit([q['rank'] for q in qs]);pre=rank_unit([q['prefix_rank'] for q in qs])
        c=groups[m,a,f];c['units']+=1;c['rank_'+rank]+=1;c['strict_prefix_rank_'+pre]+=1
        c['prompts']+=len(qs);c['paired_positions']+=sum(q['gap'] is not None for q in qs)
        c['discrete_ties_in_paired_positions']+=sum(q['discrete_tie'] is True for q in qs)
        for q in qs:
            if q['gap'] is not None:positions[m,a,f].append(q['gap'])
        entry=dict(model=m,arm=a,family=f,unit=u,rank=rank,strict_prefix_rank=pre,questions=qs)
        for field in ('strict_content','semantic_content'):
            if a=='D' or f=='open' or (field=='semantic_content' and f!='rule'):continue
            val=consensus([q[field] for q in qs]);code={False:'wrong',True:'correct',None:'unresolved'}[val]
            crosstabs[m,a,f,field][code+'/'+rank]+=1;entry[field]=code
        unit_rows.append(entry)
    for key,c in groups.items():
        x=positions[key];c['median_gold_margin_among_paired_prompts']=median(x) if x else None
    anchor=defaultdict(Counter)
    for (m,id,a),rows in perq.items():
        if a=='D' or id not in refs:continue
        ws=gold[id]['human_or_program_winner']; w, l=rows[ws],rows[1-ws]
        ct=anchor[m,a];ct['prompts']+=1
        ct['false_target_expected_equals_false_claim']+=l['expected_equals_incorrect_claim']
        if all(r['fields']['expected'][1] is not None for r in rows):
            ct['both_expected_resolved']+=1;ct['expected_changes_with_target']+=w['fields']['expected'][1]!=l['fields']['expected'][1]
    compact=lambda d:{'/'.join(k):v for k,v in sorted(d.items())}
    cross={}
    for m in ('B0','Qwen'):
        for measure in ('strict_content','semantic_content'):
            c=crosstabs[m,'S','rule',measure]
            wrong_and_rank_right=c.get('wrong/correct',0)
            cross[f'{m}/S/rule/{measure}']=dict(among_all_units=ratio(wrong_and_rank_right,sum(c.values())),among_correctly_ranked=ratio(wrong_and_rank_right,sum(v for k,v in c.items() if k.endswith('/correct'))))
    for m in ('B0','Qwen'):
        c=Counter()
        for f in ('arithmetic','rule'):c.update(crosstabs[m,'S',f,'strict_content'])
        cross[f'{m}/S/closed/strict_content']=dict(among_all_units=ratio(c['wrong/correct'],sum(c.values())),among_correctly_ranked=ratio(c['wrong/correct'],sum(v for k,v in c.items() if k.endswith('/correct'))))
    by_scope=defaultdict(Counter);calibration={}
    for row in records:
        if row['family']=='rule' and row['arm']!='D':
            fields=row['fields'];mc=fields.get('match')
            for field,(cat,_,ok) in fields.items():by_scope[row['model'],row['arm'],row['id'].split('/')[-1],field][cat]+=1
            if mc and mc[0] in ('false_accept','false_reject'):by_scope[row['model'],row['arm'],mc[0],'associated_expected'][fields['expected'][0]]+=1
    for m in ('B0','Qwen'):
        for a in 'TSJD':
            for family in ('anchor','arithmetic','rule','open'):
                matched=[q for q in records if q['model']==m and q['arm']==a and q['family']==family]
                z=[q['natural']['Z'] for q in matched if q['natural'] is not None]
                calibration[m,a,family]=dict(n_directions=len(matched),natural_digits=len(z),min_Z=min(z,default=None),mean_Z=sum(z)/len(z) if z else None,
                    score_digits=Counter(q['natural']['digit'] for q in matched if q['natural'] is not None))
    strata=defaultdict(Counter)
    for u in unit_rows:
        if u['family']=='open':strata[u['model'],u['arm'],gold[u['unit']]['length_stratum']][u['rank']]+=1
    result=dict(status='POSTHOC_CPU_DIAGNOSTIC',formal_route=read(F/'route.json')['action'],hashes={str(f.relative_to(ROOT)):sha(f) for f in files},script_sha256=sha(Path(__file__)),
        resources=dict(raw_receipts_verified=1584,unique=1512,repeats_checked_not_double_counted=repeat_count,max_float64_abs_error=worst,new_forwards=0,training_steps=0,API_calls=0,GPU_hours=0),
        scope='Frozen 84 prompts and 68 units per model. Open rows are previously revealed development labels. No new significance tests or route.',
        rank_definition='Unique archived natural Score digit, one unambiguous Score label, six-way conditional expectation from CPU float64 logits. Strictly larger wins; tie, unavailable and observed reversal separate. Rule source correct only if both questions correct. No synthetic Score or imputed zeros.',
        prefix_definition='Only remove suffix after emitted digit and EOS requirement; check exact original output grammar through that digit. Other_prefix_format_defect retains a natural scalar in exploratory rank only. Missing_or_ambiguous has no defensible unique mark. Q requires a unique Expected at first line in the suffix sensitivity.',
        semantic_definition='Rule reference and winner regenerated from literal question and target. Resolve exact destination, whole quoted place, affirmative location or site-uses-destination sentence with matching role qualifier; full site/city counts as setting. Other free text remains unresolved. For T check semantic prior correctness and preservation too. Unreadable and wrong never merged.',
        rule_gold=refs,content_wrong_rank_right_fractions=cross,open_development_strata=compact(strata),field_error_by_scope=compact(by_scope),natural_digit_readout=compact(calibration),format_directions=compact(outfmt),natural_unit_rank=compact(groups),rule_fields=compact(field_counters),target_dependence=compact(anchor),content_rank_tables=compact(crosstabs),unit_evidence=unit_rows,rule_direction_evidence=[r for r in records if r['family']=='rule' and r['arm']!='D'])
    return result
if __name__=='__main__':
    result=audit()
    (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
