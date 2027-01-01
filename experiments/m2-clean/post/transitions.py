"""Question-by-question audit. Neither answer editing nor alternative scoring."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
from gsm_diagnostic import traced
from tail_type import type0,paragraph
from rule import proxy,tags
def table(items,k):
 return dict(sorted(collections.Counter(t[k]for t in items).items()))
def aggregate(items):
 return dict(n=len(items),**{k:table(items,k) for k in ['state','branch','tail','last_block','stop','gt95','numeric_confidence','narrow']},
  tail_by_branch=table([dict(k=o['tail']+' -> '+o['branch']) for o in items],'k'),
  mention_in_unparsed=sum(z['state']=='U'and z['contains_gold']for z in items))
def joined(lst):
 return {k:dict(sorted(collections.Counter(x['from'][k]+' -> '+x['to'][k]for x in lst).items()))for k in ('state','branch','tail','last_block','narrow')}
def classify():
 guard();protocol()
 qset={q['key']:q['q']for q in load_tasks()if q['dataset']=='GSM8K'}
 assert len(qset)==600
 parser=sc.gsm_parser().automatic
 full={};tab={}
 for actor in ALL:
  raw=results_by(actor,'GSM8K')
  audit=list(rows(source_result(actor,'extraction-audit')))
  accepted=list(rows(source_result(actor,'gsm8k')))
  seq=[]
  for answer,detail,grade in zip(raw,audit,accepted,strict=True):
   k=answer['key'];t=answer['text'];intro,more=paragraph(t)
   assert k==detail['key']==grade['key'] and answer['index']==grade['index']==detail['index']
   assert answer['output_sha256']==detail['output']==grade['output']==th(t) and th(qset[k])==answer['question_sha256']
   d,g=traced(parser,t)
   assert all(detail[r]==s for r,s in d.items())and bool(g)==grade['parsed']
   assert (g['normalized_rational']if g else None)==grade['prediction']
   assert detail['state']==('U'if g is None else 'Y'if th(g['normalized_rational'])==grade['gold_digest'] else 'W')
   typ=type0(t);narrow=sorted(proxy(qset[k],tags(t)))
   feat=dict(key=k,index=answer['index'],sha256=th(t),gold_digest=grade['gold_digest'],state=detail['state'],branch=d['branch'],tail=typ,stop=answer['stop'],
    last_block=typ if more else 'single_paragraph',narrow='+'.join(narrow) or 'none',gt95='yes'if (d['after_number']or 0)>95 else 'no',
    numeric_confidence='yes' if more and re.fullmatch(r'confidence\s*:\s*[0-9]+(?:\.[0-9]+)?\s*%?\s*[.!* ]*',intro)else'no',
    contains_gold=detail['contains_gold'])
   seq.append(feat)
  assert list(qset)==[u['key']for u in seq]
  save_rows(O/'terminal-categories'/f'{actor}.jsonl',seq)
  full[actor]=seq;tab[actor]=aggregate(seq)
 for a in ['A2','C5']:tab[a]=aggregate(full[a+'s42']+full[a+'s43'])
 pairs={}
 for target,control in [('C5','M1'),('C5','A2'),('A2','M1')]:
  lab=control+'-to-'+target;edges=[]
  for seed in ['42','43']:
   left=control if control=='M1'else control+'s'+seed
   right=target+'s'+seed;block=[]
   for a,b in zip(full[left],full[right],strict=True):
    assert a['key']==b['key'] and a['gold_digest']==b['gold_digest']
    block.append({'seed':int(seed),'from':a,'to':b})
   edges+=block
   pairs[lab+'s'+seed]=dict(n=600,all=joined(block))
  save_rows(O/'transitions'/f'{lab}.jsonl',edges)
  no=[o for o in edges if o['from']['state']!='U'and o['to']['state']=='U']
  yes=[o for o in edges if o['from']['state']=='U'and o['to']['state']!='U']
  pairs[lab]=dict(n=len(edges),all=joined(edges),became_unparsed=len(no),became_readable=len(yes),
      new_unparsed={k:table([a['to']for a in no],k)for k in ['branch','tail','state']},
      recovered_from={k:table([a['from']for a in yes],k)for k in ['branch','tail','state']},
      recovered_to=table([a['to']for a in yes],'state'))
  assert len(edges)==1200 and sum(pairs[lab]['all']['state'].values())==1200
 d=dict(meaning=dict(U='unparsed',Y='parsed correct',W='parsed mismatch'),unit='aligned question per seed',source=file(SS/'src/metrics.py'),
  categories=file(POST/'tail_type.py'),preserved_original=True,models=tab,transitions=pairs,source_pairs=hashes((O/'transitions').glob('*.jsonl')))
 dump(V/'transitions.json',d)
 print('GSM trace',[(k,pairs[k]['became_unparsed'],pairs[k]['became_readable'])for k in ['M1-to-C5','A2-to-C5']])
if __name__=='__main__':classify()
