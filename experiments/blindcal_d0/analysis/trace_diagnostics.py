"""Post-hoc text diagnostics only. Never used to select examples, modify frozen flags or fit."""
import sys,re,operator
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import truth
def tolerance(t,trace):
    # Deliberately narrow, independent *descriptive* checks for common equivalent forms.
    # True here does not enter the frozen numerator.
    k=t['kind'];x=t.get('x');v=t['value'];b=t['context']
    lines=[a.strip()for a in trace.splitlines() if a.strip()]
    if len(lines)!=2 or lines[1]!='Reference: '+v or not lines[0].startswith('Work:'):return ''
    terms=[a.strip().lower().replace(' ','').replace('×','*')for a in lines[0][5:].split(';')]
    def same(a,c,y):return y in (f'{a}+{c}={a+c}',f'{c}+{a}={a+c}')
    if k=='column'and 1<len(terms)<=3 and same(x,b,terms[-1]):
        prefix=terms[:-1]
        if set(prefix)<={f'current={x}',f'baseline={b}'}and len(set(prefix))==len(prefix):return 'column_bound_fields'
    if k=='crates'and len(terms)==2 and same(x,b,terms[0]) and same(x+b,b,terms[1]):return 'serial_addition'
    if k=='gallery'and len(terms)==4:
        y=t['y']
        bindings={k.lower()+'='+str(v)for k,v in zip(t['links'].values(),[x,y])}
        if set(terms[:2])==bindings and same(x,y,terms[2].removeprefix('total='))and terms[3]==f'{x+y}-{b}={v}':return 'correct_shelf_shorthand'
    if k=='consensus'and len(terms)==5 and terms[0]=='keys=intake,filter,outlet':
        if set(terms[1:4])=={s+'='+v for s,v in t['states'].items()}and terms[4]==('yes'if t['branch']else 'no'):return 'valid_states_extra_keys_prefix_ambiguous'
    return ''
def details(r,m):
    f=truth.parse(r['question']);k=f['kind']
    t=m['text'];w=t.split('Reference:')[0].removeprefix('Work:')
    s=re.sub(r'\s+','',w.lower().replace('≤','<=').replace('≥','>=').replace('×','*'))
    lt=(f['x']>f['b']) if 'x'in f else False
    extra={};n=m['block']['value']
    alt=tolerance(f,t) if m['correct'] and not m['checked'] else ''
    flags=[]
    if alt:flags.append(alt)
    if k in ['both','priority','band','unless_mutex']:
        op={'<':operator.lt,'>':operator.gt,'<=':operator.le,'>=':operator.ge}
        cmps=[(int(a),b,int(c))for a,b,c in re.findall(r'(?:^|;)(\d+)([<>]=?)(\d+)(?=;|$)',s)]
        if any(not op[b](a,c)for a,b,c in cmps):flags.append('literal_false_inequality')
        if s.split(';')[-1] in ('yes','no')and (s.split(';')[-1]=='yes')!=f['branch']:flags.append('explicit_wrong_branch')
        if k=='unless_mutex':
            extra=dict(high=lt,pump=f['pump'],interlock=f['interlock'],expected_first=f['branch'])
            if not lt and f['pump']=='on'and f['interlock']=='armed':flags.append('pump_only_armed')
            if lt and f['pump']=='on'and f['interlock']=='armed':flags.append('both_on_armed')
    if k=='studio':
        b=f['b'];q,rem=f['quotient'],f['rem'];nt=f['n']
        flags.append('nonzero'if rem else 'exact')
        extra=dict(total=nt,divisor=b,quotient=q,rem=rem,correct_bags=(q+int(rem!=0)+2))
        if rem and n==str(q+2):flags.append('floor_instead_of_ceil')
        if n==str(nt+2*b):flags.append('items_instead_of_bags')
        if n is None and bool(re.search(r'Reference:\s*'+r['gold']+r'(?!\d)',t)):flags.append('correct_inline_unusable')
        if f'{nt}={b}*{q}+{rem}'in s:flags.append('exact_euclidean_identity')
        if any((int(y)*int(z)+int(a)!=nt or int(a)>=b)and b in (int(y),int(z)) for y,z,a in re.findall(r'(?:total=|'+str(nt)+r'=)(\d+)\*(\d+)\+(\d+)',s)):
            flags.append('invalid_explicit_total_factoring')
    if k=='courier':
        ok=f['yes'];rate=f['rate'];extra=dict(valid_readings=ok,count=len(ok),rate=rate)
        if n==str(sum(ok)):flags.append('eligible_sum')
        if n==str(sum(ok)*rate):flags.append('rate_times_eligible_sum')
        odds=[v for v in f['reads']if v%2]
        if n==str(sum(odds)*rate):flags.append('rate_times_all_odd')
        if n==str(sum(odds)):flags.append('all_odd_sum')
        if any(int(y)<=int(z)for y,z in re.findall(r'(?:^|;)(\d+)>(\d+)(?=;|$)',s)):flags.append('literal_false_inequality')
        if any(int(y)%2 for y in re.findall(r'(?:^|;)(\d+)isnotodd(?=;|$)',s)):flags.append('misread_parity')
    return flags,extra

def main():
    clear_devices();verify_pin()
    q=read(D/'seals/text-analysis.json');pg=read(PRIV/'program.json')
    assert len(q['typed'])==768
    byid={};groups=defaultdict(Counter);bins=defaultdict(Counter);coverage=defaultdict(Counter)
    for k,r in pg.items():
        f=r['family'];extra=[];cat='legacy'if f in OLD else 'proxy'
        for j in range(4):
            key=job_id(k,'q',j);a=q['typed'][key]
            tags,ref=details(r,a)
            byid[key]=dict(view=k,draw=j,source=r['source'],family=f,flags=tags,support=ref)
            addenda=bool(set(tags)&{'column_bound_fields','serial_addition','correct_shelf_shorthand'})
            extra.append(addenda)
            for g in [cat,f]:
                for mode in (['greedy','all']if not j else ['all']):
                    z=groups[g+'/'+mode]
                    z.update(tags);z['n']+=1;z['correct_final']+=a['correct'];z['verified']+=a['checked']
                    z['matched_equivalent_pattern']+=addenda
            for x in tags:
                for mode in (['greedy','all']if not j else ['all']):
                    z=bins[f+'/'+x+'/'+mode];z['n']+=1;z['value_right']+=a['correct'];z['verified']+=a['checked']
                    z['value_wrong']+=not a['correct']
        for category in ('official','final_only','sensitivity'):
            good=k in q['chosen']
            if category=='final_only':good=any(q['typed'][job_id(k,'q',x)]['correct']for x in range(4))
            if category=='sensitivity':good=good or any(extra)
            if good:
                for g in (f,cat):coverage[g+'/'+category][r['source']]+=1
    both={k:sum(n==2 for n in count.values())for k,count in coverage.items()}
    out=dict(scope='post-hoc only; do not amend frozen metrics; condition signatures are not mutually exclusive; ambiguous key declarations do not qualify',
        protocol=pin(),summaries=groups,by_flag=bins,source_upper_and_sensitivity=both,
        traces_sha256=hashfile(D/'seals/text-analysis.json'))
    put(D/'tables/trace-diagnostics.jsonl',''.join(compact(dict(job=k,**row))+'\n' for k,row in byid.items()),True)
    write(D/'tables/trace-diagnostics.json',out)
    for key in ['legacy/greedy','legacy/all','proxy/greedy','proxy/all','studio/greedy','courier/greedy','unless_mutex/greedy']:
        print(key,compact(groups[key]))
    print(compact(both))
if __name__=='__main__':main()
