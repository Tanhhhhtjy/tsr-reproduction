"""Frozen blind GSM8K reveal. /mnt/ultrarag_env/bin/python -IB verify_reveal.py [--check]"""
import hashlib
import json
import os
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))
import prepare

AN = prepare.BRIEF.parent/'retention-blind'
LOCK = OUT/'reveal-input-lock.json'
LOCK_HASH = '868b5c5cf35355d8b041bc3467da67110055e8fb82ecd22f1cfe965b82d0c7d8'
SEED = 20261123
ARMS = ('B0','PL')

# Requested quantity / native unit of the frozen numeric gold, read from the
# original question and worked reference, before joining either model identity.
UNIT_ROWS = """
8-point bucks|695
Instagram likes|649
Junebugs per day|928
Pokemon cards|198
balls|340
bananas|751
batches of oatmeal cookies|525
berries per trip|924
blue birds|1135
bookcases|1240
books|394 673 907
bottles of water|912
boxes|322
calories|927
candies|535
cards|579
carrot sticks|472
cars|627
cents|286
cents per pump|607
cherries|975
chips per person|1250
copies|88
corn chips|961
corns and cannolis|406
cows|255
crayon colors|449
days|397 490 617
degrees|580
degrees Celsius|1113
diapers per day|1214
dollars|11 58 61 78 131 158 162 164 187 237 258 274 304 354 387 409 422 426 455 482 539 540 563 631 653 671 708 778 785 796 799 805 843 943 984 986 1024 1034 1037 1076 1169 1223 1229
dollars per day|0
dollars per month|1003
dollars per ticket|904
dollars per week|893
dollars per year|614
downloads|10
eggs|1164
face masks|1178
feet|355 833
feet of crepe paper|1276
fireworks|700
fish per aquarium|245
floor|253
fourth-grade boys|364
fruit roll-ups per person|110
gallons|1051
gallons per person|1199
girls|95 176
glasses and plates|753
glasses of water per week|102
goats|850
good days|672
grams of protein per week|594
homes|854
hours|51 96 353 706 774 905 945 1000 1100 1288
hours per painter|1046
inches|616
insects|232
kilograms|1092
kittens|54
lawn-mowing times|210
lemons|1265
lions|794
liters|80
loads of laundry per year|1056
magazines per year|1227
matches|755
meals|1285
meters per week|3
miles|39 1095 1186
miles per hour|19 38 452
minutes|7 444 1077 1117
minutes per day|475
more CDs|529
more boxes of cereal|720
more groups|749
new limbs|309
oranges|860 972
oranges per person|437
ounces of sugar|335
packs|856
packs of gum|730
paintball guns per person|334
pencils|773
pens|1291
people|718 760 998 1096
percent|458 1094 1159 1239
pets|91
pieces of rolls|375
pizzas|1066
popsicle sticks|505
portraits and selfies|1017
pounds|257 734
pounds of butter|609
pounds of laundry|77
pounds of ore|1026
pupils|376
puppies|761
quarts|709
quilt blocks|85
rings|86
seconds|183 797
shells|922
signatures|677
slices|396
socks and dishes|844
stickers|1058
stripes per zebra|404
students|618
toys|884
trips|459
vines|234
water balloons|932
weeks|307 1013
windows|271 727
yards of material|903
years|167 279 623 644 881 931
yellow balloons|913
"""
CONVERSIONS = {
    '93a85a009bcdff99844152e371e70b251756f156fb4dec73df55e2958bd4e1b7':
        (7, 'hours', 'minutes', 2, 120, '120 minutes or 2 hours'),
    'd93a6ada41ad1cb714216d0aff4965b9928d58cbd1abf9be0cf7d657bbfc2626':
        (797, 'minutes', 'seconds', 9, 540, '540 seconds, which is equivalent to 9 minutes'),
    'e6488bac9c83c130b2b18cf830625717d94793720a70f7531eaa798bec8db001':
        (797, 'minutes', 'seconds', 9, 540, '540 seconds ÷ 60 seconds per minute = 9 minutes'),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    index = {r['response_id']:r for r in rows}
    assert len(index) == len(rows)
    return index


def check_blind():
    assert sha(LOCK) == LOCK_HASH
    for name,expected in prepare.load(LOCK)['sha256'].items():
        assert sha(prepare.PROJECT/name) == expected, name
    m = prepare.load(prepare.MANIFEST)
    for name,digest in m['packet_sha256'].items():
        assert sha(OUT/'packets'/name) == digest
    packets = records(OUT/'packets/reviewer-a.jsonl')
    assert packets == records(OUT/'packets/reviewer-b.jsonl')
    final = records(AN/'final-annotations.jsonl')
    prov = records(AN/'resolution-provenance.jsonl')
    decisions = prepare.load(AN/'main-decisions.json')
    a = records(prepare.PROJECT/'writing/superaris/retention-blind/reviewer-a.jsonl')
    b = records(AN/'reviewer-b.jsonl')
    combined = records(AN/'disagreements.jsonl')
    need = records(AN/'adjudicate.jsonl')
    assert len(packets) == 400 and set(packets)==set(final)==set(prov)==set(a)==set(b)==set(combined)
    assert len(need)==24 and all(combined[rid]==v for rid,v in need.items())
    assert set(need)=={rid for rid,v in prov.items() if v['resolution']!='direct_both_clear'}
    assert set(decisions['custom'])=={rid for rid,v in prov.items() if v['resolution'].startswith('use_')}
    for rid,r in final.items():
        body = packets[rid]['response']
        assert combined[rid]['question']==packets[rid]['question'] and combined[rid]['response']==body
        assert combined[rid]['reviewer_a']==a[rid] and combined[rid]['reviewer_b']==b[rid]
        for note in (a[rid], b[rid], r):
            lo,hi = note['evidence_span']
            assert 0<=lo<hi<=len(body) and body[lo:hi]==note['evidence_quote']
        mode=prov[rid]['resolution']
        if mode=='direct_both_clear':
            assert a[rid]['status']==b[rid]['status']=='clear'
            assert Fraction(a[rid]['normalized_rational'])==Fraction(b[rid]['normalized_rational'])
            assert r==b[rid]
        elif mode=='both_ambiguous':
            assert a[rid]['status']==b[rid]['status']=='ambiguous' and r==a[rid]
        else:
            assert decisions['custom'][rid]['action']==mode
            _,reader,status=mode.split('_')
            chosen={'a':a,'b':b}[reader][rid].copy()
            if status=='ambiguous':
                chosen.update(status=status,normalized_rational=None,claimed_answer=None)
            assert r==chosen and r['status']==status
        if r['status']=='ambiguous':
            assert r['normalized_rational'] is None and r['claimed_answer'] is None
        else:
            assert r['status']=='clear' and str(Fraction(r['normalized_rational']))==r['normalized_rational']
    counts=Counter(r['resolution'] for r in prov.values())
    assert decisions['expected']==dict(direct_clear=counts['direct_both_clear'],
        custom_clear=counts['use_a_clear']+counts['use_b_clear'],
        ambiguous=sum(v['status']=='ambiguous' for v in final.values()),total=len(final))
    return packets,final,prov,dict(counts)


def compare(i,r,body,unit,gold):
    if r['status']=='ambiguous':
        return None,None,'frozen_ambiguous',None
    val=Fraction(r['normalized_rational'])
    label=r['unit']
    if label==unit:
        return val==gold,str(val),'same_unit',None
    if (i,label,unit) in {(452,'mph','miles per hour'),(833,'英尺','feet'),(1199,'加仑','gallons per person')}:
        if i==1199 and 'each person' not in r['evidence_quote'].lower():
            return None,None,'per_person_basis_unresolved',None
        return val==gold,str(val),'equivalent_label',None
    conv=CONVERSIONS.get(r['response_id'])
    if conv is not None:
        row,source,target,x,y,witness=conv
        if (i,label,unit,val)==(row,source,target,x) and witness in body:
            converted=val*60
            assert converted==Fraction(y)
            return converted==gold,str(converted),'explicit_exact_conversion',witness
    return None,None,'unit_comparison_unresolved',None


def measure(left,right):
    assert len(left)==len(right)==200
    delta=[int(b)-int(a) for a,b in zip(left,right)]
    rng=random.Random(SEED)
    draws=sorted(sum(delta[i] for i in rng.choices(range(200),k=200))/200 for _ in range(1000))
    gain=dict(point=sum(delta)/200,lo=draws[24],hi=draws[974])
    sys.path.insert(0,str(prepare.STUDY.parent/'judge-b1-20261123/src'))
    from validation import boot_paired
    assert boot_paired(left,right,SEED)==gain
    counts=Counter((bool(a),bool(b)) for a,b in zip(left,right))
    return dict(B0_correct=sum(left),PL_correct=sum(right),denominator=200,PL_minus_B0=gain,
                both_correct=counts[True,True],both_wrong=counts[False,False],
                PL_repair=counts[False,True],PL_damage=counts[True,False])


def main():
    packets,final,provenance,resolutions=check_blind()
    manifest=prepare.load(prepare.MANIFEST)
    assert sha(OUT/'prepare.py')==manifest['verification_source_sha256']
    for name,expected in manifest['private_files_sha256'].items():
        assert sha(prepare.VAULT/name)==expected
    corpus,box,dataset_hash=prepare.inputs()
    mapping,golds,scores=(prepare.read_sealed(box,name) for name in ('identity-map','gold','original-scores'))
    assert set(mapping)==set(final)==set(scores)
    src={(r['index'],r['arm']):r for r in corpus}
    ids=prepare.load(prepare.PLAN)['generation_retention']['indices']['GSM8K']
    units={}
    for line in UNIT_ROWS.strip().splitlines():
        unit,indices=line.split('|')
        for number in indices.split():
            index=int(number)
            assert index not in units
            units[index]=unit
    assert set(units)==set(ids)==set(map(int,golds)) and len(src)==400
    grouped=defaultdict(dict)
    for rid,note in final.items():
        m=mapping[rid];i=m['source_index'];arm=m['arm']
        assert arm in ARMS and arm not in grouped[i]
        c=src[i,arm];s=scores[rid];g=Fraction(golds[str(i)].replace(',',''))
        assert m['receipt_sha256']==c['receipt_sha256'] and c['gold']==golds[str(i)]
        assert (s['extracted'],s['correct'])==(c['prediction'],c['score'])
        assert packets[rid]==prepare.packet(c,rid)
        ok,number,method,witness=compare(i,note,c['response'],units[i],g)
        grouped[i][arm]=dict(response_id=rid,blind_status=note['status'],
            adjudication=provenance[rid]['resolution'],claimed_answer=note['claimed_answer'],
            normalized_rational=note['normalized_rational'],unit=note['unit'],unit_method=method,
            in_gold_unit=number,conversion_witness=witness,blind_correct=ok,
            evidence_quote=note['evidence_quote'],evidence_span=note['evidence_span'],
            frozen_prediction=s['extracted'],frozen_correct=s['correct'])
    assert all(set(v)==set(ARMS) for v in grouped.values()) and len(grouped)==200
    rows=[dict(index=i,gold_rational=str(Fraction(golds[str(i)].replace(',',''))),
               gold_unit=units[i],**grouped[i]) for i in ids]
    old=measure(*[[r[a]['frozen_correct'] for r in rows] for a in ARMS])
    frozen_gain=prepare.load(prepare.SCORES)['records']['GSM8K']
    assert old['PL_minus_B0']=={k:frozen_gain[k] for k in ('point','lo','hi')}
    def scenario(b0,pl):
        values=[]
        for arm,fill in zip(ARMS,(b0,pl)):
            values.append([fill if r[arm]['blind_correct'] is None else r[arm]['blind_correct'] for r in rows])
        return measure(*values)
    scenarios=dict(ambiguous_all_wrong=scenario(False,False),ambiguous_all_correct=scenario(True,True),
                   paired_minimum=scenario(True,False),paired_maximum=scenario(False,True))
    changes={}
    for a in ARMS:
        c=Counter((r[a]['frozen_correct'],r[a]['blind_correct']) for r in rows)
        changes[a]={'official_'+x+'_blind_'+y:c[l,v] for x,l in [('right',True),('wrong',False)]
                    for y,v in [('right',True),('wrong',False),('ambiguous',None)]}
    return dict(post_hoc=True,official_outcome='RETENTION_INCONCLUSIVE',blind_input_lock_sha256=sha(LOCK),
        final_annotations_sha256=sha(AN/'final-annotations.jsonl'),main_decisions_sha256=sha(AN/'main-decisions.json'),
        prep_manifest_sha256=sha(prepare.MANIFEST),dataset_sha256=dataset_hash,script_sha256=sha(Path(__file__)),
        resolutions=resolutions,unit_methods=dict(Counter(r[a]['unit_method'] for a in ARMS for r in rows)),
        final_ambiguous={a:sum(r[a]['blind_status']=='ambiguous' for r in rows) for a in ARMS},
        scoring_ambiguous={a:sum(r[a]['blind_correct'] is None for r in rows) for a in ARMS},
        frozen_original=old,blind_scenarios=scenarios,changes=changes,
        scoring='Compare exact fractions in the reference unit. Ambiguous cases remain null in rows. All four scenarios keep the original denominator of 200. Mixed assignments bound the paired difference.',
        bootstrap=dict(unit='paired original question',order='frozen evaluation-plan indices',seed=SEED,draws=1000,
                       resample_size=200,sorted_zero_based_indices=[24,974],checked_against='original validation.boot_paired'),
        rows=rows,new_generations=0,new_training_runs=0,new_api_calls=0,api_usd=0)


if __name__=='__main__':
    assert sys.argv[1:] in ([],['--check'])
    result=main()
    data=(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    prepare.immutable(OUT/'blind-results.json',data,0o444,sys.argv[1:]==['--check'])
    print(json.dumps({k:result[k] for k in ('final_ambiguous','scoring_ambiguous','unit_methods','blind_scenarios','changes')},indent=2))
