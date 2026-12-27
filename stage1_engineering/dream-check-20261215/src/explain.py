"""Post hoc decomposition, not a new outcome or truth label."""
from pathlib import Path
import sys,collections,itertools,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
assert read(R/'checks/recomputed.json')['verified']
s=read(R/'summary.json');r=read(R/'rows.json');f=read(R/'inputs/frame.json')
def get_text(path):return {v['id']+v['slot']:v['text'] for v in read(path)['rows']}
notes=get_text(receipt('notes'));out=get_text(receipt('answers'));out.update(get_text(R/'cap/raw/answers.json'))
def words(t):return re.findall('[a-z0-9]+',t.lower())
def grams(s,k=8):
 w=words(s)
 return set(tuple(w[j:j+k]) for j in range(len(w)-k+1))
def quality(ids,arm,a):
 at={'both_N':0,'both_Y':0,'split':0}
 for i in ids:
  z=r[i][arm][a]['votes']
  at['both_N' if z=='NN' else 'both_Y' if z=='YY' else 'split']+=1
 return at
def stats(st):
 ids=set(r)-set(s[st]['withdrawn']);seen={};paths={};detail={}
 for i in sorted(ids):
  t=r[i];bad=not t['archive_good'];step='transmitted_hit' if st=='original' else 'visible_hit'
  follow={a:t[a][step] for a in 'QH'};answers={a:t[a][st]['approved'] for a in 'QH'}
  path=''.join(a if follow[a] else '-' for a in 'QH')
  pattern=''.join(a if answers[a] else '-' for a in 'QH')
  if bad:paths.setdefault(path,collections.Counter())[pattern]+=1
  for a in 'QH':
   x=t[a];raw=notes[i+a] if st!='original' or not x['fallback'] else ''
   overlap=grams(raw)&(grams(f[i]['draft'])-grams(f[i]['q']))
   detail[i+a]=dict(test=follow[a],pass_final=answers[a],copied_draft_8gram_beyond_prompt=bool(overlap),mentions_draft=bool(re.search(r'\bdraft\b',raw,re.I)),prior_good=t['archive_good'])
 diff={}
 for name,fr in [('all',ids),('prior_good',{i for i in ids if r[i]['archive_good']}),('prior_bad',{i for i in ids if not r[i]['archive_good']}),('hard',{i for i in ids if r[i]['hard']}),('matched_prompt',{i for i in ids if r[i]['same_input']}),('changed_prompt',{i for i in ids if not r[i]['same_input']})]:
  d={}
  for a in 'QH':
   final={i for i in fr if r[i][a][st]['approved']}
   x=collections.Counter()
   for k in ['direct','read_draft']:
    pre={i for i in fr if r[i][k]}
    x[k+'_gain']=len(final-pre);x[k+'_loss']=len(pre-final)
   d[a]=dict(n=len(fr),passed=len(final),changes=x,quality=quality(fr,a,st),new_over_old_pool=sorted(i for i in final if not r[i]['known']),new_over_old_pool_and_last_trial=sorted(i for i in final if not r[i]['known'] and not r[i]['direct'] and not r[i]['read_draft']),mentions_draft=sum(detail[i+a]['mentions_draft'] for i in fr),quoted_ngram=sum(detail[i+a]['copied_draft_8gram_beyond_prompt'] for i in fr))
  diff[name]=d
 return dict(by_group=diff,history_bad_path=paths,flags=detail)
x={k:stats(k) for k in ('original','supplement')}
x['examples']={}
ids=set(r)-set(s['supplement']['withdrawn'])
if '489' in ids:
 assert '90 words' in f['489']['q']
 x['examples']['489']=dict(requested=90,counts={a:len(out['489'+a].split()) for a in 'QH'},mentions_90={a:'90' in notes['489'+a] for a in 'QH'},method='whitespace split, descriptive only')
if '2284' in ids:
 x['examples']['2284']=dict(chess_in_text={a:bool(re.search(r'\bchess\b',out['2284'+a],re.I)) for a in 'QH'},chess_in_advice={a:bool(re.search(r'\bchess\b',notes['2284'+a],re.I)) for a in 'QH'},method='mention, no grade assigned from string')
write(R/'checks/secondary.json',x)
for k in ['original','supplement']:print(k,x[k]['history_bad_path'],x[k]['by_group']['all'])
print(x['examples'])
