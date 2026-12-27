"""Descriptive parsing diagnostics only. Never used to change choice."""
import sys,os,collections,math,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
def inspect(t):
 if parse(t['text'],t['finish'])!=None:return 'valid',False
 l=[x.strip() for x in t['text'].splitlines() if x.strip()]
 if t['finish']!='stop':return 'unfinished',False
 if len(l)==0:return 'blank',False
 if len(l)==1:return 'no_explanation',False
 marks=re.findall(r'(?i)verdict\b',t['text'])
 why='no_keyword' if not marks else 'multiple_keywords' if len(marks)>1 else 'other_format'
 stripped=re.sub(r'^\s*[#>\-\+\s]*','',l[-1]).replace('**','').replace('\x60','')
 return why,parse('\n'.join(l[:-1]+[stripped]),t['finish']) is not None
def run():
 z=read(R/'rows.json')
 reported={}
 for name,stage in [('M1','verify'),('Mf1','verifyF')]:
  labels=collections.defaultdict(collections.Counter)
  for r in read(receipt(stage))['rows']:
   i,a=r['id'],r['slot'];test=i.startswith('c')
   if not test and i not in z:continue
   panel=z[i]['panel'] if not test else 'fixture'
   cell='|'.join([panel,name,a[0],a[1:].replace('B','')]);t=labels[cell]
   desc,m=inspect(r);t['attempts']+=1;t[desc]+=1;t['only_markdown']+=int(m)
   k=parse(r['text'],r['finish'])
   if k:
    t['position_'+k]+=1
    if k!='NEITHER':t['selected_'+a[1 if k=='FIRST' else 2]]+=1
  reported.update(labels)
 rows={i:s for i,s in z.items() if s['panel']=='extension'}
 def ag(ids):
  if not ids:return dict(n=0)
  group=[rows[i] for i in ids]
  return dict(n=len(group),P_F=compare(group,'P','F')['main'],P_D=compare(group,'P','D')['main'],P_bad_format=sum(v['policy']['M1']['H']['P']['state']=='invalid' for v in group),P_swap=sum(v['choice']['P']=='H' for v in group))
 ids=sorted(rows,key=lambda i:(-rows[i]['proposal']['M1']['tokens'],digest(i)))
 quartile=math.ceil(len(ids)/4)
 assert not (set(ids[:quartile])&set(ids[quartile:]))
 result=dict(health=reported,longest=ag(ids[:quartile]),shorter=ag(ids[quartile:]),without_match=ag([i for i in ids if not set(rows[i]['proposal']['M1']['same'])&set('BH')]),plan=hfile(R/'checks/instrument.sha256'),program=hfile(Path(__file__)),row_hash=hfile(R/'rows.json'))
 write(R/'checks/instrument.json',result)
 print('cases',len(reported),'all',sum(g['attempts'] for g in reported.values()),'would_match_if_markdown_stripped',sum(g['only_markdown'] for g in reported.values()))
if __name__=='__main__':run()

