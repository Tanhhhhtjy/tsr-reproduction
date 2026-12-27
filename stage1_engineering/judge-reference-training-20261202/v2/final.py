"""Read-only reproduction; --record writes the separate final CPU verification receipt."""
import argparse,hashlib,json,os,re,subprocess,sys
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
D=HERE.parent
ROOT=D.parents[1]
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--record',action='store_true')
    args=cli.parse_args()
    assert __debug__ and os.environ['CUDA_VISIBLE_DEVICES']==''
    env={k:os.environ[k] for k in ('CUDA_VISIBLE_DEVICES','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','USE_TORCH','USE_TF','USE_FLAX','TOKENIZERS_PARALLELISM')}
    assert env['HF_HUB_OFFLINE']==env['TRANSFORMERS_OFFLINE']=='1' and env['USE_TORCH']=='0'
    calls=[]; prefix=[sys.executable,'-IB']
    for name,options in [('src/panel.py',['--check']),('src/make_protocol.py',['--check']),('src/test_static.py',[]),
                         ('v2/check.py',['layouts','--check']),('v2/check.py',['tests','--check']),('v2/check.py',['archive','--check']),
                         ('v2/make_protocol.py',['--check'])]:
        cmd=prefix+[str((D/name).relative_to(ROOT))]+options
        out=subprocess.run(cmd,cwd=ROOT,check=True,text=True,capture_output=True)
        calls.append(dict(argv=cmd,exit_code=out.returncode,stdout=out.stdout.strip(),stderr=out.stderr.strip()))
    p=read(D/'protocol-draft-v2.json');base=read(D/'protocol-draft.json')
    archive=read(HERE/'archive.json'); layout=read(HERE/'layouts.json'); tests=read(HERE/'tests.json')
    # Second count independent of the new parser, directly on sealed archived text + IDs.
    upstream=D.parent/'judge-reference-interface-20261202'
    links=read(upstream/'formal/inputs/NEW-Cal-ref-links.json')
    truth={r['id']:r for r in read(upstream/'evidence/truth.json')}
    seal=read(upstream/'formal/checks/NEW-Cal-ref-seal.json')['hashes']
    rec={r['id']:r for r in archive['rows']}
    totals=Counter()
    for r in links:
        if r['arm']!='R' or r['repeat']:continue
        key=r['key'];raw_path=upstream/'formal/raw/NEW-Cal-ref'/(key+'.json')
        assert sha(raw_path)==seal[key]==rec[r['id']]['sha256']
        d=read(raw_path);t=truth.get(r['id'])
        if not t or t['surface']!='primary':continue
        if d['reference'][0]=='cap':
            assert not d['eos'] and len(d['output_ids'])==128
            totals['right_censored_primary']+=1
        if d['reference'][0]!='format':continue
        totals['old_primary_format']+=1
        nonblank=[s for s in d['text'].split('\n') if s.strip()]
        last=nonblank[-1] if nonblank else ''
        good=last=='Reference: '+t['value']
        unique=len(re.findall('reference:',d['text'],re.I))==1
        parsed=rec[r['id']]
        assert good==parsed['literal_final_true']
        eligible=unique and 1<=len(nonblank)<=11 and d['eos'] and last.startswith('Reference: ')
        assert eligible==(parsed['v2_parse_only']=='value')
        totals['literal_final_correct']+=int(good)
        totals['eligible_correct']+=int(eligible and good)
        totals['eligible_wrong_final']+=int(eligible and not good)
        totals['duplicate_literal_correct']+=int(good and not unique)
    assert dict(totals)==dict(old_primary_format=20,right_censored_primary=3,literal_final_correct=16,eligible_correct=14,eligible_wrong_final=4,duplicate_literal_correct=2)
    assert {k:base[k] for k in ('model','review','data','training','terminal_routes','seed','scope')}=={k:p[k] for k in ('model','review','data','training','terminal_routes','seed','scope')}
    assert p['gates']['reference']['terminal_thresholds']==base['gates']['reference']['terminal_thresholds']
    assert p['gates']['regression']==base['gates']['regression'] and p['gates']['pool']==base['gates']['pool']
    assert all(p['pins'][k]==v for k,v in base['pins'].items())
    ledger=tests['accounting'];assert ledger['all_caps_s']>21600>ledger['reference_mean96_s']
    assert not {'torch','peft','vllm'}.intersection(sys.modules)
    report=dict(state='STATIC_V2_VERIFIED_AWAITING_MAIN_ACCEPTANCE',contract_sha256=sha(D/'protocol-draft-v2.json'),
                preserved_v1_sha256=sha(D/'protocol-draft.json'),writer_review_sha256=p['revision']['review_sha256'],
                v1_pins_preserved=len(base['pins']),verified_pins=len(p['pins']),environment=env,commands=calls,
                quantitative_layouts=layout['counts'],max_layout_tokens=layout['maxima'],
                static_test_cases=tests['static_cases'],positive_certificates=tests['training_certificate_fixtures'],
                historical_reparse='old prompt/censored at 128; diagnostics only',archived_receipts_rechecked=len(rec),
                independently_counted=totals,resource_forecast=ledger,
                evidence_sha256={k:sha(HERE/k) for k in ('layouts.json','tests.json','archive.json')},
                pending=['owner freeze','real independent blind labels and reliability/adjudication','real native trajectory and fallback yields, full target audit','fresh dialogue self-KL zero and dynamic smoke/restore/memory/rate','all scientific gates'],
                fit_authorized_by_this_receipt=False,scientific_gates_run=0,model_forwards=0,training_steps=0,external_api_calls=0,leased_gpu_seconds=0)
    raw=(json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True)+'\n').encode()
    out=HERE/'static-verification.json'
    if args.record:out.write_bytes(raw)
    else:assert out.read_bytes()==raw
    print(report['state'],report['contract_sha256'],report['static_test_cases'],len(calls),'exit 0')
if __name__=='__main__':main()
