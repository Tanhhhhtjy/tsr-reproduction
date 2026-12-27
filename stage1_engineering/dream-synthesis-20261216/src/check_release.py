"""Offline integrity checks for all displayed data and local links."""
from pathlib import Path
import collections,csv,sys,re,math
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
class CheckPage(HTMLParser):
 def __init__(self):
  super().__init__();self.ids=set();self.stack=[];self.anchors=[];self.radios=[];self.labels=[];self.dots=collections.Counter();self.lines=[];self.numbers=[];self.capture='';self.checked=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs);assert 'src'not in a and tag not in ['script','object','img','iframe','embed','base','link'] and not any(k.startswith('on')for k in a)
  if 'id'in a:
   assert a['id']not in self.ids;self.ids.add(a['id'])
  if tag=='a':self.anchors.append(a['href'])
  if tag=='input':
   assert a['type']=='radio' and a['name']=='budget';self.radios.append((a['id'],a['aria-controls']))
   if 'checked'in a:self.checked.append(a['id'])
  if tag=='label':self.labels.append(a['for'])
  if 'data-state'in a:self.dots[a['data-state']]+=1
  if tag=='tr':self.lines.append([])
  if tag in ('td','th','strong'):self.capture=''
  if tag not in ('meta','input','br'):self.stack.append(tag)
 def handle_data(self,data):
  if self.stack and self.stack[-1]in('td','th','strong'):self.capture+=data
 def handle_endtag(self,tag):
  assert self.stack.pop()==tag,tag
  if tag in('td','th'):self.lines[-1].append(self.capture)
  if tag=='strong'and self.stack[-1]=='div':self.numbers.append(float(self.capture))
def links(base,refs):
 for name in refs:
  if name.startswith('#'):continue
  assert not name.startswith(('/','http','file:','mailto:','javascript:'))
  dest=(base/name).resolve();assert dest.is_relative_to(P)and (dest.is_file() or dest==R/'checks/publication.json'),dest
def inputs_table(n):
 with (R/'checks'/(n+'.csv')).open()as file:return list(csv.DictReader(file))
def main():
 index=(R/'index.html').read_text()
 s=read(R/'summary.json');a=CheckPage();a.feed(index);a.close()
 assert not a.stack and not re.search(r'http(s)?://|url\(|@import|<script|<iframe',index)
 assert all(z[1:]in a.ids for z in a.anchors if z.startswith('#'))
 links(R,a.anchors)
 assert len(a.radios)==14 and a.checked==['q7'] and a.labels==[p[0]for p in a.radios]
 assert len(a.numbers)==14*4
 assert len(a.lines)==25 and len(a.dots)==5 and sum(a.dots.values())==s['N']['topics']==140
 for k in s['classification']:
  if k!='total':assert a.dots[k]==s['classification'][k]
 for i,(inp,target)in enumerate(a.radios,start=1):
  assert target in a.ids and inp=='q'+str(i)
  assert ('#'+inp+':checked ~ #'+target+'{display:block}')in index
  v=s['finite'][i-1]
  for j,key in enumerate(['any','five','first','uniform']):
   assert abs(float(a.lines[i][j+1])-v[key])<=.0051 and float(a.lines[i][j+1])==a.numbers[(i-1)*4+j]
 for k,name in enumerate(['supported','reversed','rest','total']):
  line=a.lines[21+k]
  r=s['bridge']['groups']['all_'+name];t=r['6']
  assert int(line[1])==r['n'] and line[2]==str(t['H'])+'/'+str(t['opportunities'])and line[3]==str(t['B'])+'/'+str(t['opportunities'])
  assert abs(float(line[4])-t['mean_delta_pp'])<.0051
 mat=[list(map(int,r[1:4]))for r in a.lines[16:19]]
 assert mat==s['cross_delta_positive']['cells']
 assert list(map(int,a.lines[19][1:4]))==list(map(sum,zip(*mat))) and sum(map(sum,mat))==134
 assert len(inputs_table('topics'))==140 and len(inputs_table('bridge'))==12 and len(inputs_table('finite'))==14
 for row in inputs_table('finite'):
  assert all(float(x)==s['finite'][int(row['k'])-1][key]for key,x in row.items())
 assert all(sha(R/'checks'/k)==v for k,v in s['verified_checks'].items())
 assert s['inputs']==3249 and s['resources']['fit']==s['resources']['api']==s['resources']['formal_tests']==0
 assert s['vote_join']['AB_win']==39 and s['vote_join']['dual']==31 and s['vote_join']['BR_joint']==31 and s['vote_join']['NN_won']==40
 assert s['posterior_groups']['all_no']['all14']==19
 assert f"{s['original_pairs']['all']['tail_share']*100:.2f}"=='26.97'
 assert s['paired']['replacement_no_longer']['win']==27 and s['paired']['replacement_no_longer']['n']==28
 assert s['conditional_only']['n']==41
 assert s['history']['contrast']['gain']==8 and s['history']['contrast']['loss']==14
 assert s['prior_past']['any']['independent']['yes']==15
 assert s['resources']['total_A800_seconds_eight_20261216']==read(R/'checks/registry.json')['session_seconds']
 docs={};nlinks=0
 for path in [R/'REPORT.md',*sorted((P/'analysis'/R.name).glob('*.md'))]:
  content=path.read_text();refs=re.findall(r'\]\(([^)]+?)\)',content)
  links(path.parent,refs);nlinks+=len(refs)
  docs[str(path.relative_to(P))]=sha(path)
 assert len(docs)==4
 out=dict(verified=True,documents=docs,markdown_links=nlinks,html_anchors=len(a.anchors),radio_states=len(a.radios),dots=sum(a.dots.values()),table_rows=len(a.lines),interactive_numbers=len(a.numbers),client_side_script=False,remote_dependencies=0,browser_render='not tested',page=sha(R/'index.html'),summary=sha(R/'summary.json'),receipt_chain=len(s['verified_checks']),code=sha(__file__))
 emit('checks/publication.json',out);assert read(R/'checks/publication.json')==out;print('Checked',out)
if __name__=='__main__':main()
