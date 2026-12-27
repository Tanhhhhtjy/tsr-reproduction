"""CPU-only forensic reconstruction. Run with the local rebuild environment, -IB."""
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

if os.environ.get("CUDA_VISIBLE_DEVICES") != "":
    raise SystemExit("Run with CUDA_VISIBLE_DEVICES=''")
import torch
from safetensors import safe_open
from transformers import AutoTokenizer

OUT = Path(__file__).resolve().parent
F = OUT.parent / "formal"
ENG = OUT.parent.parent
ROOT = ENG.parent
V = ENG / "judge-reference-training-20261202/v3"
VF = V / "formal"
PIN = "3d30ff86d8339c647f41c0287534e3cb13e7897706b425dc25a4277854e67eaf"
BASE = ENG / "judge-visibility-probe-20261129/assets/qwen"
sys.path.insert(0, str(V / "src"))
from objectives import unwrap, operands, solve
torch.set_num_threads(1)
EOS = {151643, 151645}
MODELS = ("Qwen", "Joint", "Cal", "v3")

def read(f):
    return json.loads(f.read_bytes())

def sha(f):
    d = hashlib.sha256()
    with f.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 << 20), b""):
            d.update(chunk)
    return d.hexdigest()

def canonical(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def text_sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def verify_fit():
    p = read(F.parent/"protocol-draft.json")
    assert sha(F.parent/"protocol-draft.json") == PIN
    old = read(F/"evidence-index.json")
    for file, h in (old["files"] | old["delivery_sha256"]).items():
        assert sha(F/file) == h, file
    assert sha(F/"logs/commands.jsonl") == old["command_journal_sha256"]
    manifest = ENG/'judge-reference-interface-20261202/evidence/model-files.json'
    assert sha(manifest) == read(V/'protocol.json')['pins'][str(manifest.relative_to(ROOT))]
    base = {k:v for k,v in read(manifest).items() if (ROOT/k).parent == BASE}
    assert len(base)==17 and canonical(base)==p['model']['base_manifest_sha256']
    for file, meta in base.items():
        assert (ROOT/file).stat().st_size == meta['bytes'] and sha(ROOT/file)==meta['sha256']
    release = read(F/"checks/fit-release.json")
    inp = read(F/"checks/input.json")
    for file,h in inp['hashes'].items(): assert sha(F/"inputs"/file)==h
    blocks=read(F/"inputs/blocks.json")
    assert canonical(blocks)==inp['schedule']==p['fit']['schedule']['digest']
    assert len(blocks)==len(release['receipt_sha256'])==1277
    streams=Counter(); used=Counter(); masked=[]; trained=defaultdict(Counter)
    for i,(b,h) in enumerate(zip(blocks,release['receipt_sha256']),1):
        path=F/'steps'/f'{i:04d}'
        assert sha(path/'receipt.json')==h
        r=read(path/'receipt.json')
        assert r['step']==b['step']==i and r['updated'] and r['original_denominator']==len(r['pairs'])==len(b['bt'])==4
        assert sha(path/'bt.safetensors')==r['bt_file_sha256']
        for x,slot in zip(r['pairs'],b['bt']):
            assert x['row']==slot['row'] and x['position']==slot['position']
            if slot['mask']: used[x['row']]+=1
            else:
                assert x['term']==x['forwards']==0
                masked.append(x['row'])
        expected=([b['ce']] if b['ce'] else [])+[b['kl']]
        assert [[x['kind'],x['id']] for x in r['streams']]==expected
        for x in r['streams']:
            assert x['coefficient']==float(Fraction(p['fit']['active_block_coefficient'][x['kind']]))
            streams[x['kind']]+=1; trained[x['kind']][x['id']]+=1
    assert len(used)==5105 and set(used.values())=={1} and streams==release['streams']
    assert sorted(masked)==[2045,7637,8237] and all(t==2 for k in ('objective','open') for t in trained[k].values())
    origin=read(F/'checkpoints/fit-origin.json');binding=origin['binding'];cp={}
    for i in release['checkpoints']:
        path=F/'checkpoints'/f'{i:04d}'
        c=read(path/'commit.json')
        assert c['step']==i and c['binding']==binding and c['next_block']==(canonical(blocks[i]) if i<len(blocks) else None)
        for file,h in c['files'].items():assert sha(path/file)==h
        cp[str(i)]=sha(path/'commit.json')
    assert sorted(int(f.name) for f in (F/'checkpoints').iterdir() if f.is_dir() and f.name.isdigit())==release['checkpoints']==[1,*range(64,1277,64),1277]
    teacher=read(F/'teacher/index.json')
    assert binding['protocol']==PIN and binding['teacher']==sha(F/'teacher/index.json') and binding['initial']==teacher['init']==p['fit']['expected_initial_parameter_hash']
    assert Counter(x['binding']['kind'] for x in teacher['rows'])=={'score':24,'dialogue':24}
    for x in teacher['rows']:assert x['equal'] and x['KL']==0 and sha(F/'teacher'/x['file'])==x['sha256']
    assert read(F/'smoke/continuous.json')==read(F/'smoke/restored.json')
    summary=read(F/'summary.json'); ledger=read(F/'resource-ledger.json')
    leases={f.stem:read(f) for f in sorted((F/'leases').glob('*.json'))}
    assert list(leases.values())==ledger['leases'] and sum(x['charged_seconds'] for x in leases.values())==summary['charged_gpu_seconds']==ledger['gpu_seconds']<28800
    assert len({v['uuid'] for v in leases.values()})==1 and summary['fits_started']==len([r for r in leases.values() if r['stage']=='fit'])==1
    assert summary['external_API']==ledger['API_calls']==0 and summary['route']=='STOP_REFERENCE'
    bad=[(k,v) for k,v in leases.items() if v['exit_code']]
    assert len(bad)==1 and bad[0][1]['stage']=='ref-REFERENCE-parent'
    repairs=read(F/'checks/technical-repairs.json')
    assert read(F/'checks/gate-import.json')['passed'] and all(x['rc']==0 for x in read(F/'checks/monitor-diagnosis.json')['probes'])
    assert bad[0][1]['charged_seconds']==repairs['items'][1]['charged_seconds'] and 'TimeoutExpired' in (F/repairs['items'][1]['failed_log']).read_text()
    assert all(summary['gates'][k] is None for k in ('RANKING','REGRESSION','POOL'))
    assert release['adapter_sha256']==sha(F/'checkpoints/1277/adapter/adapter_model.safetensors')
    return dict(protocol_sha256=PIN,base_manifest_sha256=canonical(base),full_manifest_file_sha256=sha(manifest),base_files_verified=len(base),
                formal_fit_id=origin['fit_id'],fit_count=1,formal_steps=len(blocks),unique_safe_human_pairs=len(used),masked_rows=sorted(masked),
                schedule_sha256=canonical(blocks),fit_streams=streams,graded_adapter_sha256=release['adapter_sha256'],initial_hash=binding['initial'],
                step_receipts_and_bt_tensors_hashed=len(blocks),checkpoint_commit_hashes=cp,teacher_tensors_verified=48,cold_restore_equal=True,
                lease_seconds={k:v['charged_seconds'] for k,v in leases.items()},gpu_seconds=ledger['gpu_seconds'],api=0,repairs=repairs['items'],
                failed_lease_id=bad[0][0],untested=['RANKING','REGRESSION','POOL'],input_hashes=inp['hashes']),trained

def parse(tok, ids, special, size):
    assert 1<=len(ids)<=224 and not EOS.intersection(ids[:-1])
    stopped=ids[-1] in EOS
    text=tok.decode(ids[:-1] if stopped else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    if not stopped:
        assert len(ids)==224
        return 'cap','no_native_EOS',None,text
    if any(v<0 or v>=size for v in ids[:-1]):return 'format','unassigned_token',None,text
    if special.intersection(ids[:-1]):return 'format','embedded_special',None,text
    if text=='Reference: OPEN':return 'open','canonical','OPEN',text
    if any(not (c in '\n\t' or c.isprintable()) for c in text):return 'format','control_character',None,text
    lines=[s for s in text.split('\n') if s.strip(' \t')]
    if len(re.findall('reference:',text,re.I|re.ASCII))!=1:return 'format','field_count',None,text
    if not lines or not lines[-1].startswith('Reference: '):return 'format','final_field',None,text
    v=lines[-1][11:]
    if not v or v.strip()!=v or any(c in '<>' or not c.isprintable() for c in v):return 'format','invalid_value',None,text
    if re.match(r'OPEN(?:\b|$)',v,re.I|re.ASCII):return 'format','noncanonical_OPEN',None,text
    if len(lines)>11:return 'format','too_many_work_lines',None,text
    if len(tok.encode(json.dumps(v,ensure_ascii=False,separators=(',',':')),add_special_tokens=False))>128:return 'capacity','grading_slot_overflow',None,text
    return 'value','committed',v,text

def eq(v,g):
    if v is None:return False
    numeric=r'[+-]?[0-9]+'
    if re.fullmatch(numeric,g):
        return bool(re.fullmatch(numeric,v)) and int(v)==int(g)
    return v.casefold()==g.casefold()

def loose_value(v,g):
    if v is None:return False
    t=v.strip().rstrip('.').strip().replace('−','-')
    if eq(t,g):return True
    if re.fullmatch(r'[+-]?\d+',g) and re.fullmatch(r'[+-]?[\d,]+(?:\.\d+)?',t):
        try:return Decimal(t.replace(',',''))==Decimal(g)
        except InvalidOperation:return False
    return False

def group_counts(rows):
    counts=Counter(r['category'] for r in rows)
    return dict(n=len(rows),counts=counts,correct=sum(r['correct'] for r in rows))

def dimensions(rows, fields, reducer):
    tables={}
    for names in fields:
        bins=defaultdict(list)
        for row in rows:bins['/'.join(str(row[k]) for k in names)].append(row)
        tables['/'.join(names)]={k:reducer(v) for k,v in sorted(bins.items())}
    return tables

def paired(old,new):
    assert set(old)==set(new)
    out={'both_correct':0,'gained':0,'lost':0,'both_wrong':0}
    for k,a in old.items():
        b=new[k];out['both_correct' if a and b else 'gained' if b else 'lost' if a else 'both_wrong']+=1
    return out

def roll_sources(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['source']].append(r)
    out=[]
    for source,pair in groups.items():
        a,b=sorted(pair,key=lambda x:x['variant'])
        assert a['variant']==0 and b['variant']==1 and a['gold']!=b['gold']
        assert all(a[k]==b[k] for k in ('family','width','style','split','source'))
        slots=[a['correct'],b['correct']]
        out.append(dict(**{k:a[k] for k in ('source','split','width','family','style')},
            ids=[a['id'],b['id']],gold=[a['gold'],b['gold']],values=[a['value'],b['value']],categories=[a['category'],b['category']],
            correct=all(slots),hits=sum(slots),same_committed_value=(a['route']==b['route']=='value' and a['value'].casefold()==b['value'].casefold()),
            only_format_rescue=all(x['correct'] or x['route'] not in ('value','open') for x in (a,b)),
            all_nonvalue_rescue=all(x['correct'] or x['route']!='value' for x in (a,b))))
    return sorted(out,key=lambda x:(x['split'],x['family'],x['source']))

def src_counts(rows):
    return dict(n=len(rows),both=sum(x['correct'] for x in rows),one=sum(x['hits']==1 for x in rows),neither=sum(x['hits']==0 for x in rows),
                same_committed_value=sum(x['same_committed_value'] for x in rows),
                upper_repair_all_format=sum(x['only_format_rescue'] for x in rows),upper_repair_all_nonvalue=sum(x['all_nonvalue_rescue'] for x in rows))

def main():
    assert __debug__ and os.environ.get('HF_HUB_OFFLINE')=='1'
    integrity, trained=verify_fit()
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    special=set(tok.all_special_ids);size=len(tok)
    obj=read(V/'private/objective.json');pub=read(V/'private/public.json')
    training=[r for r in obj if r['split']=='train']
    assert {r['id'] for r in training}==set(trained['objective'])
    picked=set(read(VF/'private/bound-join.json')['selected']['reference'])
    rows={r['id']:r for r in obj if r['split'] in ('familiar','reference')}
    rows.update({r['id']:r for r in pub if r['id'] in picked})
    assert len(rows)==184 and len(picked)==40
    ce=read(F/'inputs/ce.json')
    for r in training+[x for x in rows.values() if 'gold' in x]:
        core=unwrap(r['question']);a,b,flag=operands(core)
        assert len(str(a))==len(str(b))==r['width'] and solve(core)[0]==r['gold']
        if r['split']=='train':
            rr,_,v,_=parse(tok,ce[r['id']]['target'],special,size)
            assert rr=='value' and eq(v,r['gold'])
    train_dims=dimensions(training,[('width',),('family',),('style',),('family','width','style')],lambda xs:dict(n=len(xs),origin=Counter(ce[x['id']]['origin'] for x in xs)))
    files={'Qwen':(F,'parent'),'Joint':(F,'terminal'),'Cal':(VF,'parent'),'v3':(VF,'terminal')}
    weights={'Qwen':read(F.parent/'protocol-draft.json')['model']['base_manifest_sha256'],'Joint':integrity['graded_adapter_sha256'],
             'Cal':sha(ENG/'judge-qwen-cal-20261130/formal/checkpoints/1277/adapter_model.safetensors'),
             'v3':sha(VF/'checkpoints/0080/adapter/adapter_model.safetensors')}
    cross_layout={};details={};all_sources={};tables={};arm_integrity={};dur={}
    for name,(base,arm) in files.items():
        stage='ref-REFERENCE-'+arm;spec=sha(F.parent/'protocol-draft.json') if base==F else sha(V/'protocol.json')
        links=read(base/f'private/{stage}-links.json');seal=read(base/f'checks/{stage}-seal.json');frozen=read(base/f'private/{stage}-sealed.json')
        physical=read(base/f'inputs/{stage}.json')
        assert sha(base/f'inputs/{stage}.json')==seal['input'] and {x['key'] for x in physical}==set(seal['raw'])
        from array import array
        physical={x['key']:[hashlib.sha256(array('i',v).tobytes()).hexdigest() for v in x['xyz']] for x in physical}
        assert len(links)==len(physical)==len(seal['raw'])==197
        unique={};raw_digests={};reps=0;tokens=0;seconds=0.
        for lim in links:
            k=lim['id'];id_=lim['key'];meta=rows[k];repeat=lim['repeat']
            assert id_==text_sha(json.dumps([spec,weights[name],'REFERENCE',repeat,meta['question']],ensure_ascii=False,separators=(',',':')))
            f=base/f'raw/{stage}/{id_}.json';r=read(f);tensor=f.with_suffix('.safetensors')
            assert sha(f)==seal['raw'][id_]['receipt'] and sha(tensor)==seal['raw'][id_]['tensor']==r['tensor_sha256']
            assert r['model_sha256']==weights[name] and r['pin']==spec and r['cap']==224 and r['mode']=='ref'
            if base==F:assert r['lease']!=integrity['failed_lease_id']
            assert r['layout_sha']==physical[id_]==cross_layout.setdefault(k,r['layout_sha'])
            ids=r['output_ids'];route,reason,val,text=parse(tok,ids,special,size)
            assert r['text']==text and r['eos']==(ids[-1] in EOS) and r['stop']==('EOS' if r['eos'] else 'CAP')
            with safe_open(str(tensor),framework='pt',device='cpu') as sf:
                v=sf.get_tensor('logits');assert tuple(v.shape)==(len(ids),152064)
                for i in range(0,len(ids),12):
                    part=v[i:i+12].float();assert torch.isfinite(part).all() and part.argmax(-1).tolist()==ids[i:i+12]
            digest=(r['tensor_sha256'],tuple(ids))
            tokens+=len(ids);seconds+=r['end']-r['start']
            if repeat:
                assert raw_digests[k]==digest;reps+=1;continue
            assert k not in unique;raw_digests[k]=digest
            fr=frozen[k];assert (route,reason,val)==(fr['route'],fr['reason'],fr['value'])
            public=k in picked
            correct=route=='open' if public else route=='value' and eq(val,meta['gold'])
            category=('strict_OPEN' if correct else 'value_on_open' if route=='value' else route) if public else ('correct_value' if correct else 'wrong_value' if route=='value' else 'false_OPEN' if route=='open' else route)
            view={j:meta[j] for j in ('id','source')}
            last=next((x for x in reversed(text.splitlines()) if x.strip()),'')
            if public:
                view.update(split='OPEN',bucket=meta['bucket'],compact=meta['compact'],last_nonblank_is_OPEN=last=='Reference: OPEN')
            else:
                view.update({j:meta[j] for j in ('split','family','style','width','variant','gold')})
                field=re.fullmatch(r'\s*reference\s*:\s*(.+?)\s*',last,re.I)
                foil=meta['candidates'][1-meta['slot']]
                view.update(foil=foil,wrong_equals_other_gold=route=='value' and not correct and eq(val,foil),
                            relaxed_last_field_correct=bool(field and loose_value(field[1],meta['gold'])),
                            work_lines=max(0,sum(bool(x.strip()) for x in text.splitlines())-int(bool(field))))
                if meta['family']=='exclusive':
                    a,b,_=operands(unwrap(meta['question']))
                    def visible_parity(n):
                        matches=re.findall(r'(?<!\d)'+str(n)+r'\s*%\s*2\s*=\s*([01])\b',text)
                        return bool(matches) and all(int(x)==n%2 for x in matches)
                    view['both_printed_residues_correct']=visible_parity(a) and visible_parity(b)
            view.update(correct=correct,category=category,route=route,reason=reason,value=val,stop=r['stop'],tokens=len(ids),
                        question_sha256=text_sha(meta['question']),receipt=str(f.relative_to(ROOT)),receipt_sha256=seal['raw'][id_]['receipt'])
            unique[k]=view
        assert len(unique)==184 and reps==13
        details[name]=unique;closed=[x for x in unique.values() if x['split']!='OPEN'];sources=roll_sources(closed);all_sources[name]=sources
        dims=[('split',),('split','family'),('split','width'),('split','style'),('split','width','style'),('split','family','width','style')]
        tables[name]=dict(views=dimensions(closed,dims+[('split','variant')],group_counts),sources=dimensions(sources,dims,src_counts),
                          open=group_counts([r for r in unique.values() if r['split']=='OPEN']),open_buckets=dimensions([r for r in unique.values() if r['split']=='OPEN'],[('bucket',)],group_counts),
                          reasons={k:dict(Counter(x['reason'] for x in unique.values() if x['split']==k)) for k in ('OPEN','reference','familiar')})
        tables[name]['last_nonblank_is_OPEN']=sum(x.get('last_nonblank_is_OPEN',False) for x in unique.values())
        tables[name]['exclusive_visible_residues']=dimensions(
            [x for x in closed if x['family']=='exclusive'],[('gold',)],
            lambda xs:dict(n=len(xs),label_correct=sum(x['correct'] for x in xs),
                           both_printed_correct=sum(x['both_printed_residues_correct'] for x in xs),
                           both_printed_correct_label_wrong=sum(x['both_printed_residues_correct'] and not x['correct'] for x in xs)))
        tables[name]['relaxed_final_field_only']=dimensions(closed,[('split','category')],
            lambda xs:dict(n=len(xs),last_field_correct=sum(x['relaxed_last_field_correct'] for x in xs)))
        orig=read(base/'checks/REFERENCE-decision.json')['models'][arm]['metrics']
        indep=read(base/'checks/reference-independent.json')['models'][arm]
        for split,ck,vk in [('reference','unseen_both','valid'),('familiar','familiar_both','familiar_valid')]:
            ss=[x for x in sources if x['split']==split];vv=[x for x in closed if x['split']==split]
            assert sum(x['correct'] for x in ss)==indep[ck] and sum(x['route']=='value' for x in vv)==orig[vk]
        assert tables[name]['open']['correct']==orig['open'] and sorted(x['id'] for x in closed if x['split']=='reference')==sorted(r['id'] for r in rows.values() if r['id'] not in picked and r['split']=='reference')
        arm_integrity[name]=dict(weight=weights[name],protocol=spec,verified_unique=len(unique),bitwise_repeats=reps,matched_raw_argmax_tokens=tokens,
                                  links_sha256=sha(base/f'private/{stage}-links.json'),seal_sha256=sha(base/f'checks/{stage}-seal.json'),failed_lease_outputs=0 if base==F else None)
        dur[name]=dict(total_requests=197,total_raw_seconds=seconds,mean_seconds_per_request=seconds/197)
    transitions={}
    for left,right in [('Qwen','Joint'),('Cal','v3'),('Cal','Joint'),('v3','Joint')]:
        z={}
        for split in ('reference','familiar','OPEN'):
            d1={k:x for k,x in details[left].items() if x['split']==split};d2={k:details[right][k] for k in d1}
            z[split]=dict(views=paired({k:x['correct'] for k,x in d1.items()},{k:x['correct'] for k,x in d2.items()}),
                          category_transition=Counter(d1[k]['category']+' -> '+d2[k]['category'] for k in d1))
            if split!='OPEN':
                sm=lambda a:{s['source']:s['correct'] for s in all_sources[a] if s['split']==split}
                z[split]['source_both_correct']=paired(sm(left),sm(right))
        transitions[left+' -> '+right]=z
    result=dict(scope='REFERENCE historical reconstruction; all slices and oracle diagnostics post hoc',integrity=integrity,raw=arm_integrity,
                seconds=dur,code_sha256=sha(Path(__file__)),train_objective= train_dims,models=tables,transitions=transitions,source_pairs=all_sources,views=details)
    tmp=OUT/'results.pending';tmp.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n');tmp.replace(OUT/'results.json')
    print('Verified all four model packages and joint training archive.')
if __name__=='__main__':main()
