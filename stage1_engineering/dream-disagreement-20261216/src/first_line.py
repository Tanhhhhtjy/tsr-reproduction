"""POST HOC frozen failure explanation only; never a second gate."""
import sys,re,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from paired import paired
C=collections.Counter
def first(r):
 t=r['text'].strip()
 l=[x.strip() for x in t.splitlines() if x.strip()]
 if not l:return None,'blank',''
 v=parse('\n'.join(l[1:]+l[:1]),r['finish'])
 m=re.fullmatch(r'Verdict\s*:\s*(FIRST|SECOND|NEITHER)[.!]?',l[0],re.I)
 raw=m[1].upper() if m else 'unparsed'
 assert v==None or v==raw
 return v,raw,digest('\n'.join(l[1:]))
def aggregate(records,rival,mechanical):
 a=C();orders=C();states=C();change=C();single=C();first_raw=C();choices={};exact={};lines=C();X=[];Y=[]
 for i,(one,two,w) in records.items():
  (u,r,_),(v,s,_)=first(one),first(two);first_raw.update([r,s])
  a.update([u or 'null',v or 'null']);orders[str(u)+'|'+str(v)]+=1
  z=resolve(u,v,rival);states[z['state']]+=1;choices[i]=z['choice']
  lines['frozen_last_valid']+=sum(parse(t['text'],t['finish'])!=None for t in (one,two))
  lines['same_position']+=int(u==v and u in ('FIRST','SECOND'))
  lines['same_entry']+=int(z['state'] in ('keep','replace'))
  lines['same_neutral']+=int(z['state']=='both_abstain')
  if mechanical:
   target='both_abstain' if w==None else 'keep' if w=='B' else 'replace'
   cat='equivalent' if not w else 'numeric' if i[2]=='n' else 'rule'
   for k,o in zip((u,v),(0,1)):
    want='NEITHER' if not w else 'FIRST' if (w=='B')==(o==0) else 'SECOND'
    single[cat+'_n']+=1;single[cat+'_right']+=int(k==want)
   exact[i]=z['state']==target
   single[cat+'_n2']+=1;single[cat+'_right2']+=int(exact[i])
  else:
   yy=lambda x:int(w[x]=='YY')
   b=yy('B');h=yy(rival)
   X.append(yy(z['choice']));Y.append(b)
   if b!=h:
    change['only_'+('B' if b else rival)]+=1
    change['right_'+('B' if b else rival)]+=X[-1]
 result=dict(n=len(choices),labels=a,raw=first_raw,orders=orders,states=states,lines=lines)
 if mechanical:
  result.update(content=single,flipped_both_correct=sum(exact[f'c{j}{key}0'] and exact[f'c{j}{key}1'] for j in range(6) for key in 'nr'))
 else:result.update(vs_B=paired(X,Y),one_good=change)
 return result,choices
def run():
 assert hfile(R/'checks/first-line.sha256')=='005b906e270b02c24c4ad705fddde5c5c3d4834bc695a00838f97566a7f1ed0e'
 assert read(R/'checks/locked.json')['choices']==hfile(R/'choices.json')
 doc=read(R/'rows.json');res={};tally={};comp={};total=C()
 for name,a in [('M1','verify'),('Mf1','verifyF')]:
  assert hfile(receipt(a))==read(R/'checks/locked.json')['outputs'][a]
  rows={(x['id'],x['slot']):x for x in read(receipt(a))['rows']}
  c={i:(rows[i,'DBH'],rows[i,'DHB'],v['correct']) for i,v in example().items()}
  res[name+'_test'],_=aggregate(c,'H',True)
  for panel in ('old','extension'):
   for k in ('H','S') if name=='M1' else ('H',):
    key='_'.join((name,panel,k));changes=C();sets={}
    for way in ('D','P'):
     data={}
     for i,r in doc.items():
      if r['panel']!=panel or k not in r['votes']:continue
      fb=r['policy'][name][k][way]['fallback']
      slot='D' if fb else way
      x,y=rows[i,slot+'B'+k],rows[i,slot+k+'B']
      data[i]=(x,y,r['votes'])
      if way=='P':
       if fb:changes['no_draft']+=1
       else:
        for l,t in [(x,'B'+k),(y,k+'B')]:
         e=rows[i,'D'+t];changes['matched_attempts']+=1
         changes['same_first_raw']+=first(e)[1]==first(l)[1]
         changes['entire_text_same']+=l['text']==e['text']
         changes['same_body']+=first(l)[2]==first(e)[2]
     res[key+'_'+way],sets[way]=aggregate(data,k,False)
    changes['decisions_changed']=sum(v!=sets['D'][i] for i,v in sets['P'].items());tally[key]=changes
  ids={i for i in doc if i in {v[0] for v in rows}}
  for (i,s),v in rows.items():
   if not (i in ids or i in c):continue
   t,head,_=first(v)
   total['all_rows']+=1;total['first_grammar_ok']+=int(t!=None);total['raw_'+head]+=1
   total['first_keyword']+=v['text'].strip().startswith('Verdict:')
   total['last_grammar_ok']+=parse(v['text'],v['finish'])!=None
 out=dict(status='diagnostic_not_eligible',program=hfile(Path(__file__)),plan=hfile(R/'checks/first-line.sha256'),row_hash=hfile(R/'rows.json'),results=res,same_order=tally,physical=total)
 write(R/'checks/first-line.json',out)
 print('physical',total,'mechanical',res['M1_test'],'real',tally['M1_extension_H'])
if __name__=='__main__':run()
