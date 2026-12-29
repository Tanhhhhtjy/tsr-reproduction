"""Final package integrity check. Offline by default. --host also binds local raw receipt digests."""
from pathlib import Path
import datetime as dt
import json,sys,hashlib
H=Path(__file__).resolve().parent
V=H.parent
HOME=V.parents[1]
sys.path.insert(0,str(H))
from verify_aggregates import verify
from gatecard import compute
import render_context, render_tables


def digest(p):
    d=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):d.update(block)
    return d.hexdigest()


def rd(p):
    return json.loads(p.read_bytes())


def hosted(a):
    # Only digest the already committed evidence. No new label joins.
    run=V/'run'
    ev=run/'evaluation'
    s6=run/'segments/06'
    last=a['resources']['segments'][-1]
    closing=rd(s6/'close.json')
    assert closing['accepted'] and closing['assessment']==a['route']
    assert closing['closing_script']==digest(V/'recovery/close_socket.py')
    assert closing['summary']==digest(V/'FIT_SUMMARY.json')
    assert closing['decision']==digest(ev/'decision.json')
    assert closing['resource_ledger']==digest(run/'resources.json')
    assert a['resources']==rd(run/'resources.json')
    assert a['evaluation']['final']==rd(ev/'decision.json')
    assert a['evaluation']['coverage']==rd(ev/'seals/bindings.json')
    assert a['evaluation']['instrument']==rd(ev/'instruments.json')
    assert a['evaluation']['metrics']==rd(ev/'panels.json')
    assert a['training']['verified']['raw_weights_sha']==digest(run/'training/formal/last/adapter_model.safetensors')
    for key,value in a['evaluation']['final']['digests'].items():
        assert digest(ev/key)==value,key
    s=rd(ev/'seals/first-input.json');q=rd(ev/'seals/questions.json')
    z=rd(ev/'seals/outputs.json')
    assert s['candidate_access'] is False and s['count']==739
    assert s['sha']==q['input']==digest(run/'inputs/postq/manifest.json')
    assert digest(run/'seals/postq.json')==q['raw']
    assert q['n']==675 and q['monitor']==64
    assert z['bindings']==digest(ev/'seals/bindings.json') and z['all_count']==sum(last['unique_counts'].values())
    assert z['model']==a['training']['verified']['raw_weights_sha']
    assert z['monitor']==digest(ev/'monitor-readings.json')
    assert a['measurement_seal']==digest(ev/'access.json')
    assert a['evaluation']['coverage']['first_candidate_access']==0
    assert a['evaluation']['coverage']['cross_slot_transfers']==0
    assert a['evaluation']['coverage']['all_candidate_swaps']
    for item in a['resources']['segments']:
        assert item['sha']==digest(HOME/item['receipt'])
    for name,h in a['recovery_hashes'].items():
        assert digest(V/'recovery'/name)==h
    for name,h in last['devices'].items():
        assert digest(s6/'devices'/name)==h
    checks=[json.loads(t)for t in (s6/'logs/cpu.jsonl').read_bytes().splitlines()]
    results=[v for v in checks if v['action']=='exit']
    status={}
    for v in results:
        assert v['log_sha']==digest(s6/'logs'/v['log'])
        status[v['step']]=v['code']
    # First attempt sealed all decisions except their aggregate: a string was passed
    # where an existing assertion requires the full monitoring record.
    assert status=={'logits-and-join':1, **{v:0 for v in ['resources','readback','fit_descriptives','reference_consistency','verify_aggregates']}}
    correction=rd(V/'recovery/decision-finish.json')
    assert correction['decision']==closing['decision']
    before=rd(V/'recovery/cpu-stop-before-join-check.json')
    assert correction['stop']==digest(V/'recovery/cpu-stop-before-join-check.json')
    for path,h in before['before'].items():
        if path.endswith('/cpu.jsonl'):
            original=b''.join((V/path).read_bytes().splitlines(keepends=True)[:2])
            assert hashlib.sha256(original).hexdigest()==h
        else:assert digest(V/path)==h
    assert before['progress']['technical_failure']==results[0]
    first_score=next(v for v in checks if v['action']=='start' and 'logits-and-join' in v['filename'])
    assert dt.datetime.fromisoformat(first_score['clock'])>dt.datetime.fromisoformat(last['end'])
    supplement=rd(H/'final_return.json')
    path=s6/'devices/post-supplement.json'
    assert digest(path)==supplement['receipt_sha'] and rd(path)==supplement['supplement']
    files=[ev/f for f in ['access.json','seals/first-input.json','seals/questions.json','seals/bindings.json','seals/outputs.json',
          'instruments.json','monitor-readings.json','monitor.json','panels.json','panel-readings.json','judgments.json','decision.json']]
    files += [path,H/'final_return.json',s6/'logs/cpu.jsonl',s6/'close.json',s6/'logs/events.jsonl',run/'resources.json',run/'endpoint-proof.json',run/'independent-training.json']
    for st in ['blind','extract','pair','postq','postc','postb']:
        files.extend([run/'seals'/f'{st}.json',run/'audit'/f'{st}.json'])
    return dict(cpu_chain=status,attempts=len(results),cpu_first_started=first_score['clock'],
                evidence={str(f.relative_to(V)):digest(f)for f in files})


def aggregate():
    assert __debug__
    checked=verify()
    assert checked['verified'] and checked['steps']==384 and 'closed' in checked
    summary=rd(V/'FIT_SUMMARY.json')
    assert digest(V/'FIT_SUMMARY.json')==digest(HOME/'FIT_SUMMARY.json')
    assert compute()==rd(H/'gatecard.json')
    presentation={'MEASUREMENTS':render_tables.render(),'COMPARISON':render_context.comparison(summary['evaluation']),
                  'FINAL_LEASE':render_context.leases(summary,rd(H/'socket_timing.json'))}
    report=(HOME/'FIT_REPORT.md').read_text()
    for name,x in presentation.items():
        assert (H/(name+'.md')).read_text().strip()==x.strip(),name
        assert x.strip() in report,name
    assert (H/'TRAINING.md').read_text().strip() in report
    for key in ['socket_measure.py','socket_audit.py','close_socket.py','segment05-cost.json','socket-rehearsal.json']:
        assert summary['recovery_hashes'][key]==digest(V/'recovery'/key)
    for label in ('fit_descriptives','reference_consistency','width_readback','variant_readback'):
        record=rd(H/(label+'.json'))
        assert record.get('decision',record.get('digest'))==rd(H/'delivery.json')['decision_sha']
    patch=rd(V/'recovery/decision-finish.json')
    for field,rel in dict(script='recovery/finish_decision.py',original='src/score_post.py',fixture='recovery/finish-fixture.json',
                          stop='recovery/cpu-stop-before-join-check.json').items():
        assert digest(V/rel)==patch[field]
    assert patch['decision']==rd(H/'delivery.json')['decision_sha'] and patch['route']==checked['route']
    assert patch['panels_unchanged'] and patch['monitor_unchanged'] and patch['judgments_unchanged']
    assert patch['extra_model_calls']==patch['original_label_loader_calls']==0 and patch['cross_check']=='agree'
    assert rd(H/'delivery.json')['summary_sha']==digest(V/'FIT_SUMMARY.json')
    assert rd(H/'delivery.json')['report_sha']==digest(HOME/'FIT_REPORT.md')
    return dict(assessment=checked,gate_count=compute()['n'],report_sha=digest(HOME/'FIT_REPORT.md'))


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in [[],['--host']]
    if sys.argv[1:]==['--host']:
        assert (V/'run/segments/06/close.json').is_file()
        x=hosted(rd(V/'FIT_SUMMARY.json'))
        dest=H/'delivery.json'
        x.update(summary_sha=digest(V/'FIT_SUMMARY.json'),report_sha=digest(HOME/'FIT_REPORT.md'),decision_sha=digest(V/'run/evaluation/decision.json'))
        if dest.exists():assert rd(dest)==x
        else:dest.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
    print(json.dumps(aggregate(),sort_keys=True))
