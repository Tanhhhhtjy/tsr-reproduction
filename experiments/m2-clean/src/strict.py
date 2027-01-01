"""Only the official IFEval validation environment is used, CPU only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
def get():
 cpu()
 sys.path.insert(0,str(B1/'src'))
 import retention_scores as val
 assert val.tests()==read(pin(B1/'validator-lock.json'))
 return val
def exercise():
 val=get()
 test=dict(key=12,prompt='Give a concise response.',instruction_id_list=['punctuation:no_comma'],kwargs=[{}])
 assert val.score_assistant('IFEval',test,'Hello!')['ok']
 assert not val.score_assistant('IFEval',test,'Hello, friend!')['ok']
 d=read(pin(SS/'inputs/conversation.json'))['source']['IFEval']
 assert file(d['path'])==d['sha256']
 count=0
 for r in rows(d['path']):
  assert len(r['instruction_id_list'])==len(r['kwargs']) and len(r['instruction_id_list'])>0
  count+=len(r['instruction_id_list'])
 assert count==read(K/'lengths.json')['evaluation']['ifeval_constraints']
 print('IFEval OK',count,'constraints; software',file(B1/'validator-lock.json'))
if __name__=='__main__':guard();exercise()
