"""What can be reused for the 430 unchanged-H rows? Existing, approved records only; no new packet."""
from pathlib import Path
import sys,json,hashlib,os,collections,math
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];P=R.parents[1]
pins={}
def get(path):
    p=R/path;x=p.read_bytes();pin=hashlib.sha256(x).hexdigest();pins[str(p.resolve().relative_to(P))]=pin
    if path.startswith('../'):
        d=path.split('/')[1];m=R.parent/d/'SHA256SUMS'
        z={f.removeprefix('./'):v for v,f in (s.split(maxsplit=1) for s in m.read_text().splitlines())}
        assert z['/'.join(path.split('/')[2:])]==pin
    return json.loads(x)
def main():
    rows=get('checks/past-rows.json')
    past=get('checks/past.json');t=past['groups']['all']['table']
    changes=[z for z in rows if z['class_id']=='replace_R']
    fronts=[z for z in rows if z['class_id']=='added']
    assert len(changes)==430 and len(fronts)==2518
    assert all(x['M1']['H']==x['D1']['H'] and x['M1']['R']!=x['D1']['R'] and x['M1']['lo']>x['D1']['lo'] and x['M1']['s']=='Mi' and x['D1']['s']=='M0' for x in changes)
    possible=[x['M1'] if 'd' in x['M1'] else x['D1'] for x in rows if 'd'in x['D1']]
    shadow=dict(n=len(possible),signed=sum(z['d'] for z in possible),avg=sum(z['d']for z in possible)/len(possible),
          near=sum(abs(z['d'])<=100 for z in possible),long=sum(z['d']>100 for z in possible),longer=sum(z['d']>0 for z in possible))
    assert shadow['signed']==t['same']['D1']['sum_d']+t['replace_R']['M1']['sum_d']+t['added']['D1']['sum_d']
    a=get('../dream-short-reject-20261216/checks/used.json')
    hist=get('../dream-disagreement-20261216/rows.json')
    it=get('../dream-disagreement-20261216/checks/intake.json')
    supply=get('../dream-supply-20261216/rows.json')
    seen=get('../dream-opportunity-20261216/private/links.json')
    withdrawn=set(get('../dream-supply-20261216/checks/withdrawn.json'))|set(get('../dream-opportunity-20261216/checks/withdrawn.json'))
    results={}
    for k,refs in a.items():
        counts=collections.Counter();tri=collections.Counter();coverage=collections.Counter();direct=collections.Counter()
        for u in refs:
            i=u['id'];z=rows[int(i)];name=z['class_id'];counts[name]+=1
            assert i not in withdrawn and z['q']==it[i]['q']==hist[i]['q'] and z['j']==u['j']
            assert z['D1']['H']==it[i]['hashes']['H'] and z['D1']['R']==it[i]['R_locked']==it[i]['hashes']['R']
            if name!='replace_R':continue
            alt=z['M1']['R']
            single={x['votes'] for x in supply.get(i,{}).get('H',[]) if x['reason']=='eligible' and x['answer']==alt}
            single|={v for word,v in hist[i]['votes'].items() if it[i]['hashes'].get(word)==alt}
            assert len(single)<=1
            val=next(iter(single),'unrated')
            coverage[val]+=1
            tri[u['hv']+'|'+u['rv']+'|'+val]+=1
            if i in seen:
                q=seen[i];assert q['q']==z['q']
                pairs=[p for p in q['labels'] if {q['tags'][n] for n in p}=={alt,z['M1']['H']}]
                direct['present' if pairs else 'missing']+=1
            else:direct['outside_panel']+=1
        results[k]=dict(n=len(refs),groups=counts,alt=coverage,H_Rold_Rcurrent=tri,previous_direct_comparison_against_alternate=direct)
    assert results['primary']['alt']=={'NN':7} and results['legacy']['alt']=={'unrated':7}
    evidence=dict(inputs=pins,scope='exact text from old disagreement, opportunity, short-reject and supply only. Other evidence is not imputed.',
        score_only_intermediate_not_performed=shadow,controls=results,
        replacement_rows=len(changes),independent_questions=len(set(z['q'] for z in changes)),both_rejections_le2500=sum(max(t['D1']['r'],t['M1']['r'])<=2500 for t in changes),
        other_distinct=len(set(z['q'] for z in changes)-{k['q'] for k in rows if k['class_id']!='replace_R'}),
        singleton_changes=sum(z['single'] for z in changes),
        second_stage_no_new_votes=True,code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    print(results,shadow,evidence['independent_questions'],evidence['singleton_changes'])
    p=R/'checks/contrast-inventory.json'
    if not p.exists():p.write_text(json.dumps(evidence,indent=1,sort_keys=True)+'\n')
    assert json.loads(p.read_bytes())==evidence
if __name__=='__main__':main()
