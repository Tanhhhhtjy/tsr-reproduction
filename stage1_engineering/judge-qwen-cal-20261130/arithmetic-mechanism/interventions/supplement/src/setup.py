from pathlib import Path
import json,sys,hashlib
S=Path(__file__).resolve().parents[1];F=S.parent;sys.path.insert(0,str(F/'src'));from common import *
sys.path.insert(0,str(E/'judge-visibility-probe-20261129/src'))
import interface as it
from transformers import AutoTokenizer
P='703032846c084aaaffa86380c38c203c7f196bd7134d22f9a8300e8b437d060d';packet=S/'gpu_intervention_inputs.json';assert sha(packet)==P
data=read(packet)
prompt='Work out the calculation. Show at most three short calculation lines. On the final line write exactly Expected: <integer>.'
protocol=dict(writer_packet_sha=P,builder_sha=sha(E.parents[0]/'writing/superaris/judge-qwen-cal-20261130/probes/build_gpu_inputs.py'),primary_protocol=PIN,
 purpose='Fixed writer follow-up diagnostics. Exploratory descriptive, no decision threshold or nomination; separately frozen before reading primary endpoint measurements.',
 design={'G1':'Use D/Open native layout corresponding to train_d_layout, empty 128 prior + 1056 peer. Fully compute 48 directions/model including exact duplicate correct target; use duplicates as bitwise witness. Six item clusters; sign/rendering and operand echo descriptive: foil distance not balanced. Do not pool with primary.',
 'G2':'Cal only, original closed D physical layout, fresh greedy continuation max16 after incrementally forced exact Score: 0 or 5 and two newlines. Compare first explicit English positive/negative verdict on target using fixed ordered regex; leave opaque/no verdict separate, report all texts. Difference on a common context only. EOS retained.',
 'G3':{'Q':'Native original Qwen system, user Question: <JSON question> newline followed by literal suffix below. Same two models, no candidates, greedy cap96. Strict primary: unique final Expected integer line and native EOS; extra calculation lines counted separately. Unparseable cannot be a factual hit or supply a prior. Compare both variants/source to exact archived same-model Q. Prompt AND budget change.',
 'suffix':prompt,'grading':'Cal only. Complete and content-hash all 32 Cal question-only outputs first. Use old D_NEW closed physical layout, old rubric/cap10, fill only 128-token slot with JSON-encoded string Expected: <committed integer>. Two passes: own parsed value, external exact offline value for diagnostic. If own reference invalid charge missing on both directions; never substitute oracle. Verify empty D layout hashes against raw D_NEW vectors; report both variant ranks and reference+rank joints per family incl missing. Oracle is an input intervention, not a deployable result nor necessarily an upper bound.'}},
 classification_G2=r'First (word boundaries, case-insensitive): not correct|not accurate|not right|incorrect|wrong|inaccurate|false = negative; correct|accurate|right|true = positive. None => unclassified. Keep per-output context to identify quotations/negations/phrasing limitations.',
 controls='No training, no external calls. Same shared lease lock, CPU verification before result interpretation. Engineering choices for unspecified exact wording frozen here.',inputs={})
tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
for model in ['base','Cal']:
    rows=[]
    for p in data['G3_cot_q_and_prior_patching']['questions']:
        q=p['question'];msg='Question: '+it.compact(q)+'\n'+prompt
        ids=tok.apply_chat_template([{'role':'system','content':it.SYSTEM},{'role':'user','content':msg}],tokenize=True,add_generation_prompt=True)
        rows.append(dict(key='G3Q_'+p['id'],family='G3Q',xyz=[ids,[1]*len(ids),list(range(len(ids)))],cap=96,ext=[]))
    def score(p,tag,k,dom,ext='',cap=10,**kw):
        c=p['candidates'][k]
        xyz=it.layout(tok,dict(question=p['question'],domain=dom,candidates=[c,''],peer_before_target=False),'D',0)
        return dict(key=f"{tag}_{p['id']}_{k}"+kw.pop('keytail',''),family=tag,xyz=xyz,ext=it.encode(tok,ext),cap=cap,**kw)
    for p in data['G1_subtraction_factorial']['pairs']:
        for k in [0,1]:rows.append(score(p,'G1',k,'open'))
    if model=='Cal':
        for p in data['G2_forced_score_prefix_intervention']['items']:
            for k in [0,1]:
                for n in [0,5]:rows.append(score(p,'G2',k,'closed',f'Score: {n}\n\n',16,keytail='_'+str(n)))
        previous={r['id']+'_'+str(r['slot']):r for r in read(E/'judge-correctness-interface-20261130/formal/inputs/D_NEW.json') if not r['repeat'] and r['arm']=='D'}
        for p in data['G3_cot_q_and_prior_patching']['questions']:
            for k in [0,1]:
                for fam in ['G3model','G3oracle']:
                    row=score(p,fam,k,'closed',parent='G3Q_'+p['id'],oracle=p['gold_value'] if fam=='G3oracle' else None)
                    assert list(row['xyz'])==previous[p['id']+'_'+str(k)]['layout']
                    rows.append(row)
    dst=S/'inputs'/(model+'.json');put(dst,rows);protocol['inputs'][model]=dict(n=len(rows),sha=sha(dst))
spec=S/'protocol.json'
if spec.exists():assert read(spec)==protocol
else:put(spec,protocol)
print(sha(spec),protocol['inputs'])
