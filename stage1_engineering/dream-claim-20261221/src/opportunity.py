"""Secondary diagnostic. Archived ballots only. No read of model outputs from the new run."""
from pathlib import Path
import hashlib,json,collections,os
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
def old(s):return E/('dream-'+s+'-20261216')
pins={}
def h(b):return hashlib.sha256(b).hexdigest()
def get(p):
    b=p.read_bytes();pins[str(p.relative_to(P))]=h(b);return json.loads(b)
def store(name,obj):
    b=(json.dumps(obj,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)+'\n').encode()
    p=R/'checks'/name
    if not p.exists():
        with p.open('xb') as f:f.write(b)
    assert b==p.read_bytes()
def code(p):return 'Y' if p=='YY' else 'N' if p=='NN' else 'U'
def wins(s):
    if None in s:return 'unknown'
    return 'over' if min(s)>0 else 'under' if max(s)<0 else 'tie' if s[0]==s[1]==0 else 'split'
def counts(obj):
    from collections import Counter as Co
    s=[v for v in obj if v['r'] is not None]
    def box(t):
        co=Co(x['h']+x['r'] for x in t)
        return dict(n=len(t),point=co,
           r_grade=Co(x['r'] for x in t),h_grade=Co(x['h'] for x in t),
           opportunities=Co(('A' if x['any_pass'] else 'U' if x['any_unresolved'] else 'N')+x['r'] for x in t),
           direct=Co(x['h']+x['r']+'_'+x['old_direct'] for x in t),
           baseline=sum(x['h']=='Y' and x['r']=='N' for x in t),
           direct_and_h=sum(x['h']=='Y' and x['old_direct']=='over' for x in t),
           direct_and_h_r=sum(x['h']=='Y' and x['old_direct']=='over' and x['r']=='N' for x in t),
           **{k:sum(x[k] and x['r']=='N' for x in t) for k in ['any_pass','any_pass_optimistic','any_2','any_2_optimistic']},
           ideal_r_keep_h=sum(x['h']=='Y' for x in t),
           ideal_r_keep_h_optimistic=sum(x['h']!='N' for x in t),
           ideal_h_keep_r=sum(x['r']=='N' for x in t),
           ideal_r_select_h=sum(x['any_pass'] for x in t),
           ideal_r_select_h_optimistic=sum(x['any_pass_optimistic'] for x in t),
           never_both_sides_with_top=sum(not x['any_pass_optimistic'] and x['r']=='Y' for x in t),
           no_unambiguous_fix=sum(not x['any_pass'] and x['r']!='N' for x in t),
           already_inverted=sum(x['r']=='Y' and x['h']=='N' for x in t),
           also_direct_inverted=sum(x['r']=='Y' and x['h']=='N' and x['old_direct']=='under' for x in t),
           amplified_inverted=sum(x['r']=='Y' and x['h']=='N' and x['old_direct']=='under' and x['up'] for x in t),
           any_top_unresolved=sum(x['any_unresolved'] for x in t),
           h_only_gain_if_perfect=sum(x['any_pass'] and x['h']!='Y' and x['r']=='N' for x in t),
           h_only_gain_direct=Co(x['alt_evidence'] for x in t if x['any_pass'] and x['h']!='Y' and x['r']=='N'),
           r_only_gain_if_perfect=sum(x['h']=='Y' and x['r']!='N' for x in t),
           both_changes_needed=sum(x['h']!='Y' and x['r']!='N' and x['any_pass'] for x in t),
           alt_can_equal_R=sum(x['R_in_top'] for x in t))
    return dict(roots=len(obj),r_missing=len(obj)-len(s),all=box(s),by_stratum={k:box([x for x in s if x['length']==k]) for k in ('R_short','near','H_short')})
def run():
    assert not os.environ.get('CUDA_VISIBLE_DEVICES')
    src=P/'analysis'/R.name/'ACCOUNTING.md'
    pol=get(R/'protocol.json')
    C=E/'dream-peer-20261218/checks'
    sample=get(C/'feasibility.json')
    ch={z['q']:z for z in sample['manifest'] if not z['training_overlap'] and not z['compared_prior']}
    orig=get(old('supply')/'rows.json')
    oldop=get(old('opportunity')/'rows.json')
    links=get(old('opportunity')/'private/links.json')
    m=get(old('pair-shift')/'inputs/mapping.json')
    a={z['id']:z for z in get(old('short-reject')/'checks/used.json')['primary']}
    oldrows={z['root']:z for z in get(C/'joined.json') if z['arm']=='old_h'}
    assert set(oldrows)==set(oldop)==set(orig)==set(links) and len(oldrows)==140
    assert set(m)==set(a) and len(m)==139 and len(ch)==124
    rows=[]
    for i,x in oldrows.items():
        q=x['q'];s=links[i];v=oldop[i]
        assert q==s['q'] and x['top'][0]['hash']==s['tags']['H']
        grades={};seen=set()
        for b in sorted(orig[i]['H'],key=lambda z:z['slot']):
            if b['reason']!='eligible' or b['score']!=x['maximum'] or b['normalized'] in seen:continue
            seen.add(b['normalized']);grades[b['answer']]=code(b['votes'])
        assert list(grades.items())==[(c['hash'],c['grade']) for c in x['top']]
        assert x['head']==code(s['vv']['H'])
        hgrade=x['head'];rgrade=None;chosen2=None;rr=None
        if q in ch:
            assert ch[q]['prior']==s['tags']['H'] and ch[q]['rival'] in grades
            chosen2=grades[ch[q]['rival']]
            assert hgrade+chosen2==ch[q]['type']
        ev='no_link';direct=None
        if i in a:
            info=a[i];fixed=m[i];rr=s['tags']['R']
            assert (q,rr,s['tags']['H'])==(fixed['q'],fixed['R'],fixed['H'])
            assert fixed['raw_index_zero_based']==info['j'] or int(fixed['raw_index_zero_based'])==info['j']
            assert code(s['vv']['H'])==code(info['hv'])
            rgrade=code(info['rv']);assert rgrade==code(s['vv']['R'])
            direct=wins(v['directions']['HR'])
            assert (direct=='over')==(info['pair']=='H') and (direct=='under')==(info['pair']=='R')
            for k in ['A','B']:
                if s['tags'].get(k) in grades and grades[s['tags'][k]]=='Y' and k+'R' in v['directions']:
                    ev=wins(v['directions'][k+'R'])
        good='Y' in grades.values();incomplete='U' in grades.values()
        rows.append(dict(q=q,h=hgrade,r=rgrade,k=len(grades),maximum=x['maximum'],top_pass=sum(c=='Y' for c in grades.values()),
          top_uncertain=sum(c=='U' for c in grades.values()),any_pass=good,any_unresolved=incomplete,any_pass_optimistic=good or incomplete,
          any_2=('Y' in (hgrade,chosen2)) if q in ch else good,any_2_optimistic=(hgrade!='N' or chosen2!='N') if q in ch else (good or incomplete),
          used=q in ch,second=chosen2,length=a[i]['stratum'] if i in a else None,old_direct=direct,alt_evidence=ev,
          up=a[i]['up'] if i in a else None,R_in_top=bool(rr in grades),source=a[i]['s'] if i in a else None))
    for k,dig in pins.items():
        if Path(k).name=='protocol.json':continue
        folder=Path(k).parts[1];path=P/'engineering'/folder/'SHA256SUMS'
        found={a.removeprefix('./'):b for b,a in (w.split(maxsplit=1) for w in path.read_text().splitlines())}
        assert found[str(Path(*Path(k).parts[2:]))]==dig,k
    assert sum(x['used'] for x in rows)==124
    out=dict(plan=h(src.read_bytes()),pins=pins,script=h(Path(__file__).read_bytes()),report='Strict known YY positive versus NN negative only; other labels are not automatically negative. No training or model output.',
             selected=counts([x for x in rows if x['used']]),all_139=counts(rows))
    for group in [out['all_139']['all'],*out['all_139']['by_stratum'].values()]:
        del group['any_2'];del group['any_2_optimistic']
    store('opportunity-rows.json',rows);store('opportunity.json',out)
    for k in ['selected','all_139']:
        print(k,out[k]['all'])
if __name__=='__main__':run()
