from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_outputs import read,pin,R,E,T,L,put
c=read('checks/coverage.json');s=read('summary.json');g=s['cohorts'];r=read('rows.json');f=read('private/frame.json')
t=c['totals'];v=c['same_question_good_bad']
assert t['different']==g['YN']['n']+g['NY']['n']
assert t['good']==g['YN']['counts']['C']+g['NY']['counts']['B']
assert t['bad']==g['YN']['counts']['B']+g['NY']['counts']['C']
assert t['direct']==g['YN']['counts']['A']+g['NY']['counts']['A']
for w in ['00','01','10','11']:
 count=sum(g['YN']['transitions'].get(d+a+b,0)+g['NY']['transitions'].get(d+('B' if b=='C' else '-')+('C' if a=='B' else '-'),0) for d in ['-','A'] for a in ['B' if w[1]=='1' else '-'] for b in ['C' if w[0]=='1' else '-'])
 assert count==v.get('good_bad='+w,0)
o=read(T/'options/rows.json');l=read(L/'rows.json');used=set(f)-set(s['withdrawn'])
known={i for i in used if 'Y' in f[i]['previous'] or o.get(i,{}).get('group') in ['one','multiple'] or l.get(i,{}).get('status')=='recovered'}
passed={j:{i for i in used if r[i][j]['qualified']} for j in 'ABC'}
union=set.union(*passed.values())
assert (len(known),len(union),len(union-known),len(known-union),len(union&known))==tuple(t[k] for k in ['previous','all_new','genuinely_added','untouched','had_both'])
new_c=passed['C']-passed['A']
assert len(new_c)==t['added_C'] and sum(f[i]['previous'][0]=='Y' for i in new_c)==t['added_C_had_M1']
assert set(c['rescues_over_selected_failures'])=={i for i in union if f[i]['previous']=='NN'}
assert t['added_C']==g['all']['comparisons']['CA']['gain']
put('checks/coverage_verified.json',dict(verified=True,archive_questions_with_confirmed=len(known),new_questions_with_confirmed=len(union),additional=len(union-known),check=pin('src/check_coverage.py'),result=pin('checks/coverage.json')))
print('unions, labels and mixed-quality comparisons verified')
