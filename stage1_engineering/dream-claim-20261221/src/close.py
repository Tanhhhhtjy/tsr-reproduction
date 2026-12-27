"""CPU terminal receipt and consistency checks after summary and manual review."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys,os,ast,re,math
R=Path(__file__).resolve().parents[1];P=R.parents[1];A=P/'analysis'/R.name
sys.path.insert(0,str(R/'src'))
from common_d import read,hfile,write,progress,protocol
assert not os.environ.get('CUDA_VISIBLE_DEVICES') and __debug__ and sys.flags.isolated
def end():
    doc=protocol()
    s=read(R/'summary.json')
    v=read(R/'checks/independent.json')
    l=read(R/'resource-ledger.json')
    rev=read(R/'checks/decomposition.json')
    z=read(R/'checks/verify-final.json') if (R/'checks/verify-final.json').exists() else None
    assert s['protocol']==hfile(R/'protocol.json')==v['protocol']
    assert s['phase']==v['route']==rev['phase'] and v['ok'] and s['phase'] in doc['exit']
    assert v['verifier']==hfile(R/'src/independent.py') and rev['code']==hfile(R/'src/mechanism.py')
    assert rev['summary']==v['summary']==hfile(R/'summary.json')
    assert l['seconds']==s['time']==v['total_gpu_seconds'] and all(not v for v in s['resource'].values())
    assert s['model_uses']==(280 if s['control']['passed'] else 32)
    if v['quality_join']:
        assert s['validity'] and rev['conditional']['all']['n']==56 and rev['both_ends']['n']==123
        assert s['changes']['clear']['clear_compared_stage']['better']==rev['conditional']['all']['gain']
        assert s['changes']['clear']['clear_compared_stage']['worse']==rev['conditional']['all']['loss']
    else:
        assert s['phase'] in ['STOP_INSTRUMENT','STOP_READOUT']
        assert not (R/'checks/pairs.json').exists() and not (R/'checks/location.json').exists()
        assert 'conditional' not in rev
    for k in ('archive-verification','past-verification'):
        row=read(R/'checks'/(k+'.json'))
        assert row['ok']
        for path,val in row.get('inputs',row.get('pins')).items():
            name=path if path.endswith('.json') else path+'.json'
            assert hfile(R/'checks'/name)==val
        assert row['checker']==hfile(R/'src'/('verify_archives.py' if k.startswith('archive') else 'verify_past.py'))
    C=R/'checks'
    trace=read(C/'control-path.json')
    assert trace['source']==hfile(R/'raw/instrument.json') and trace['code']==hfile(R/'src/control_path.py')
    assert trace['summary']['all']['all_words']==32 and trace['summary']['all']['trivial_hit']==12 and v['full_logits_rows']==254
    assert not (R/'raw/development.json').exists()
    tok=read(C/'token-accounting.json')
    B=R.parent/'judge-stage1-20261119/rebuild'
    assert tok['script']==hfile(R/'src/budget.py') and len(tok['metrics'])==16
    assert tok['call_order']==hfile(B/'src/run_chain.py') and tok['generator']==hfile(B/'src/frozen/src/tsr_shard.py')
    for f,val in tok['metrics'].items():assert hfile(B/'run'/f)==val
    for name in ('contrast-inventory','design-budget','availability'):
        row=read(C/(name+'.json'))
        if 'code' in row:assert hfile(R/'src'/(name.replace('-','_')+'.py'))==row['code']
        for f,val in row.get('inputs',row.get('pins')).items():
            assert hfile(P/f)==val,f
    assert row['cap_without_old_s300_or_duplicates_or_known_veto']==408 and row['proposed_if_no_further_withdrawal']['minimum_n']==83
    d=read(C/'design-budget.json')
    assert d['slices']['changes']['smaller_abs']==348 and d['slices']['changes']['current']['near100']==129
    assert d['D1']['sum_abs']-d['only_fill_when_needed']['sum_abs']==167406
    assert d['proposed_audit']['minimum_n']==84
    pool=read(R/'checks/pool-rows.json')
    for tag,n,y,near in [('front_h',82,115,31),('front_b',71,85,28)]:
        g=[t for t in pool if t['panel']==tag];assert len(g)==459
        assert sum(t['lower']['tie_only'] and not t['opportunities']['strict'] for t in g)==n
        assert sum(t['lower']['tie'] for t in g)==y and sum(t['lower']['tie_near'] and not t['opportunities']['strict'] for t in g)==near
    assert read(R/'checks/past.json')['groups']['all']['counts']=={'added':2518,'neither':1035,'same':1017,'replace_R':430}
    assert read(R/'checks/fixed-seven.json')['all']['mixed']['integers']['in']==7730258
    count=0;docs=0
    for folder in (A,R):
        for f in sorted(folder.glob('*.md')):
            text=f.read_text()
            docs+=1
            for url in re.findall(r'\]\(([^)\s]+)\)',text):
                target=(f.parent/url.split('#')[0]).resolve()
                assert target.is_file() and target.is_relative_to(P),(f,url)
                count+=1
    assert s['phase'] in (R/'REPORT.md').read_text() and s['phase'] in (A/'OUTCOME.md').read_text()
    assert read(R/'checks/preflight.json')['passed'] and hfile(R/'src/drive.py')==doc['code_and_inputs']['src/drive.py']
    for p in (R/'src').glob('*.py'):ast.parse(p.read_text())
    stages=[json.loads(t) for t in (R/'logs/progress.jsonl').read_text().splitlines()]
    assert any(x['stage']=='SEALED' for x in stages)
    snap=dict(ok=True,stage=s['phase'],protocol=s['protocol'],summary=hfile(R/'summary.json'),gpu_seconds=l['seconds'],
      quality_join=v['quality_join'],n_inputs=s['model_uses'],n_replicated=s['technical_replications'],links=count,docs=docs,
      verifier=hfile(Path(__file__)),checks={x:hfile(R/'checks'/(x+'.json')) for x in ('independent','archive-verification','past-verification','decomposition','control-path','token-accounting','contrast-inventory','design-budget','availability')})
    write(R/'checks/verify-final.json',snap)
    if not z:
        progress('FINAL',route=s['phase'],total=s['model_uses'],technical_replays=2,gpu_seconds=l['seconds'],wait_started=next((x['utc'] for x in stages if x['stage']=='WAIT_IDLE'),None),lease_start=l['leases'][-1]['start'],cpu_verified=True,protocol=s['protocol'],summary=snap['summary'],eta_seconds=0)
    print('validated',snap)
if __name__=='__main__':end()
