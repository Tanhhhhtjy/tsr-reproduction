"""D2 strictly descriptive audit after the blinded rows have all been scored and reconciled."""
from pathlib import Path
import sys,re,math,statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs,metrics
tab=D/'tables'
def analyze():
    clear_devices();verify_pin()
    root=tab
    assert read(root/'verification.json')['success'] and read(root/'verification.json')['protocol']==pin()
    views=read(root/'views.json');raw=read(root/'directions.json')
    w,m,_,_=jobs.corpus()
    keys={};slots={};verdict={};extraction={}
    for stage,target in [(C,'control'),(V,'post')]:
        for style in STYLES if stage==C else ['dual_front']:
            hist=Counter(); stats=Counter()
            rows=[(k,t)for k,t in w.items()if t['style']==style]
            for k,t in rows:
                c=views[k][target];unique=t['source']
                if (stage,unique)not in keys:
                    keys[stage,unique]=[c['extraction'],int(c['correct'])]
                else:
                    assert keys[stage,unique][0]==c['extraction']
                    keys[stage,unique][1]+=int(c['correct'])
                state='aligned' if c['extraction']else 'unaligned'
                stats['views']+=1;stats[state]+=1
                stats[state+'_right']+=int(c['correct'])
                stats['both_verdicts_given_slots']+=int(c['prefix'])
                stats['both_verdicts_true_claims']+=int(all(o['exact']for o in c['orders']))
                stats['opposite']+=int(c['order']=='opposite')
                for j,r in enumerate(c['orders']):
                    stats['directions']+=1;stats['verdict_given_slots']+=int(r['faithful'])
                    stats['verdict_true_claims']+=int(r['exact'])
                    stats['invalid_score']+=int(r['marks']is None)
                    if c['extraction']:
                        stats['aligned_direction']+=1
                        pos=t['winner']^j;marks=r['marks']
                        stats['aligned_verdict']+=int(r['faithful'])
                        stats['aligned_faithful_'+str(j)]+=int(r['faithful'])
                        ok=bool(marks and marks[pos]['u3']>marks[1-pos]['u3'])
                        stats['aligned_wins_'+str(j)]+=ok
                        stats['aligned_digit_range']+=int(bool(marks and marks[pos]['digit']>=4 and marks[1-pos]['digit']<=1))
                        if not c['correct']:
                            cause='unreadable'if not marks else 'verdict_not_faithful'if not r['faithful']else 'faithful_but_wrong'if not ok else 'aligned_order_ok'
                            stats['failed_view_order_'+cause]+=1
                for i,(answer,v,pos)in enumerate(zip(t['candidates'],t['claims'],t['positions'])):
                    key=jobs.cid(answer,stage)
                    if key in slots:
                        assert slots[key]['source']==unique and slots[key]['value']==v and slots[key]['slot']==i
                        continue
                    r=raw[key];actual=r['claim']['value']
                    item=dict(slot=i,expected_position=pos,source=unique,value=v,got=actual,style=style,phase=stage)
                    label='exact'if actual==v else 'missing'if actual=='NONE' else 'other_choice'if actual==t['claims'][1-i]else 'other_value'
                    item['error_type']=label
                    item['binding_ok']=r['claim']['formatted']
                    hist['unique']+=1;hist[label]+=1;hist['two_line']+=int(r['claim']['formatted'])
                    hist['slot_%d_%s'%(i,label)]+=1
                    if pos:
                        m1=re.search(r'options in order are ([A-Za-z0-9]+) and ([A-Za-z0-9]+)\.',answer)
                        m2=re.fullmatch(r'Listed: 1st=(.+?), 2nd=(.+?); Selected: (first|second)',r['text'].strip().split('\n')[0].strip())
                        if not m2:code='binding_format'
                        elif m2.groups()[:2]!=m1.groups():code='list_copy'
                        elif m2[3]!=pos:code='selection'
                        elif actual!=v:code='lookup'
                        else:code='all_correct'
                        item['binding_status']=code;hist[code]+=1
                        hist['expected_'+pos]+=1;hist['correct_'+pos]+=int(actual==v)
                    slots[key]=item
            assert hist['unique']==24 and stats['views']==24
            g=stage+'/'+style
            extraction[g]=hist;verdict[g]=stats
            assert 2*hist['exact']==sum(views[k][target]['correct_claims'] for k,t in rows)
    ids=[s for stage,s in keys if stage==V]
    assert len(ids)==12 and len(slots)==120
    joint=Counter()
    for s in ids:
        a,b=keys[C,s],keys[V,s]
        joint[str(int(a[0]))+'_to_'+str(int(b[0]))]+=1
    changed=metrics.diff(int(keys[V,s][0])-int(keys[C,s][0])for s in ids)
    unique={}
    for phase in [C,V]:
        unique[phase]=dict(both_right_sources=sum(keys[phase,s][1]==2 for s in ids),
             both_claims=sum(keys[phase,s][0]for s in ids),n=12)
    ranking=metrics.diff(int(views[k]['post']['correct'])-int(views[k]['control']['correct'])for k,t in w.items()if t['style']=='dual_front')
    mixed=read(root/'mixed.json')
    routes={};usage={}
    for a,st in [('base',Q),('post',T)]:
        routes[a]=Counter(raw[jobs.qid(k,st)]['block']['kind']for k in m)
        usage[a]=Counter(str((r[a]['hard_template'],r[a]['intrusion']))for r in mixed.values())
    ref=Counter()
    for k,t in w.items():
        r=views[k];q=r['first']
        ref['valid_reference']+=q['valid_block'];ref['correct_reference']+=q['correct'];ref['checked']+=q['checked']
        if q['valid_block']and not q['correct']:
            ref['wrong_reference']+=1
            ref['other_claim' if raw[jobs.qid(k)]['block']['value']in t['claims']else 'third_value']+=1
    out=dict(primary=hashfile(root/'metrics.json'),c_extraction_per_unique=extraction,controls=verdict,front_pairs=unique,
       source_switch=joint,front_paired_source_stat=changed,front_ranked_views=ranking,
       mixed_routes=routes,intrusion_patterns=usage,reference=ref,zero_cross_order_extraction_changes_by_construction=True,
       independence='The 24 dual_front views come from 12 distinct pairs, each reused twice. No independent extraction effect inferred from duplicate calls.')
    write(root/'extraction-traces.json',slots)
    write(root/'mechanism.json',out)
    print(compact(dict(switch=joint,changed=changed,front=unique,routes=routes,reference=ref)))
    return out
if __name__=='__main__':analyze()
