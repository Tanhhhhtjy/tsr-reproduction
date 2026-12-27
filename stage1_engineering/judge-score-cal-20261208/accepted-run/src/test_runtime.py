"""Offline wiring checks over the accepted roots and real sealed B1 receipts. No evaluation labels."""
from paths import *
from decimal import Decimal
import ast
from replay_bank import schedule
from core import receipt,coefficients
from tokenizers import Tokenizer
from safetensors.torch import load_file
import torch
from postcache_campaign import verify_stage

def handoff_fixtures():
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    import final_receipt as final
    assert final.driver_is_alive(read(RUN/'launch.json'))
    for code,lease_end in [('STOP_D0_ZERO_FIT','2026-12-08T00:02:00Z'),('INCOMPLETE',None)]:
        with TemporaryDirectory(dir=RUN/'work') as t:
            mock=Path(t)
            lease=dict(stage='fixture',started_on_empty_uuid=True,foreign_before=[],uuid='test',lease='unit',command=['test'],pid=0,seconds=7.5,began='2026-12-08T00:00:00Z',end=lease_end)
            save(mock/'leases/fixture.json',lease)
            save(mock/'resource-ledger.json',dict(gpu_seconds=7.5,leases=[lease]))
            save(mock/'launch.json',dict(pid=0,sid=0))
            save(mock/'summary.json',dict(terminal=True,route=code,formal_steps=0,stages={},panels={k:dict(status='NOT_MEASURED') for k in ('closed','public','pool')},external_api=0))
            with patch.object(final,'RUN',mock):final.summarize()
            audit=read(mock/'checks/terminal-independent.json')
            assert audit['verified'] and audit['resource_total_is_lower_bound']==(lease_end is None) and audit['terminal_route']==code
            assert code in (mock/'REPORT.md').read_text() and (mock/'checks/commands-and-evidence.json').is_file()

def main():
    torch.set_num_threads(1)
    before=read(RUN/'checks/accepted-before-launch.json');assert dict(before,launch_allowed=True)==read(RUN/'protocol-final.json')
    journal=read(RUN/'checks/launch-freeze.json')
    assert journal['final_protocol']==PIN and journal['accepted_snapshots'][-1]==filehash(RUN/'checks/accepted-before-launch.json')
    source=read(V2/'schedule-mask.json');pairs=read(V/'data/train-pairs.json');w=read(SUP/'witness-keys.json')
    active={h['position'] for b in source for h in b['human'] if h['safety_allowed']};allviews={p['id'] for p in pairs}
    for split in [False,True]:
        extra=[f'fixture-{i}' for i in range(48)] if split else None
        out=schedule(source,pairs,allviews,active,w['openKL'],extra)
        streams={s:sum(b['kl'][0]==s for b in out) for s in ('open_kl','program_kl','dialogue')}
        assert streams==dict(open_kl=426 if split else 638,program_kl=212 if split else 0,dialogue=639)
        assert len(out)==1277 and sum(h['active'] for b in out for h in b['human'])==4773 and sum(len(b['program']) for b in out)==1152
        assert all(len(b['human'])==4 for b in out)
    expected=read(RUN/'checks/witness-tasks.json')
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'));decode=lambda s:tok.decode(s,skip_special_tokens=False)
    reopened=0
    for g in expected['groups']:
        if g['b']!=1 or int(g['id'].split('-')[-1])%43:continue
        folder=RUN/'raw/witness'/g['id']
        if not (folder/'done.json').exists():continue
        for k in g['keys']:
            d=folder/k;rec=read(d/'receipt.json');v=rec['record'];raw=d/'score.safetensors'
            assert receipt(v['binding'],v['ids'],v['stop'],load_file(str(raw))['row'] if raw.exists() else None,decode)==rec
            reopened+=1
    assert reopened>=1
    from panel_reduce import GROUPS
    from panels import main as run_panels
    from rules import evaluation_route
    assert len(GROUPS['closed'])==4 and len(GROUPS['public'])==len(GROUPS['pool'])==1
    for status,expected_route in [('FAIL','STOP_SCIENTIFIC'),('INCOMPLETE','INCOMPLETE_WITH_PANEL_RECEIPTS'),('MODEL_INSTRUMENT_FAIL','STOP_TERMINAL_MODEL_FAILURE'),('PASS','REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY')]:
        assert evaluation_route(dict(CLOSED=status,PUBLIC='PASS',POOL='PASS'))==expected_route
    required={'assets','pack_training','tasks','supervisor','generate','driver','reporting','replay_bank','pack_fit','training','postcache_campaign','panel_inputs','eval_worker','panels','panel_reduce','stage_audit','final_receipt','frozen_kl','independent_science'}
    for n in required:ast.parse((SRC/(n+'.py')).read_text())
    assert (RUN/'logs/controller.log').is_file()
    handoff_fixtures()
    from test_science_fixture import run as check_synthetic_panels
    check_synthetic_panels()
    save(RUN/'checks/runtime-wiring.json',dict(status='PASS',source_files={n:filehash(SRC/(n+'.py')) for n in sorted(required)},active_human=len(active),program_views=len(allviews),split_and_original_schedule='PASS',archived_scientific_gate_unchanged=True,reopened_real_native_B1=reopened,terminal_report_fixtures=['STOP_D0_ZERO_FIT','INCOMPLETE'],four_panel_routes=True,synthetic_independent_gate_replay=['CLOSED','PUBLIC','POOL'],protocol=PIN))
if __name__=='__main__':main()
