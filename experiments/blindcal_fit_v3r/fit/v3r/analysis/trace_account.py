"""Training-only format accounting on exactly the same generated token sequences. Never used for selection."""
from pathlib import Path
import sys,importlib.util,collections,os,re
HOME=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HOME/'src'))
import fit_common as cfg
import jobs, layout, verify_work as current
from collections import Counter,defaultdict

def run():
    cfg.clear_devices()
    path=cfg.D/'src/verify_work.py'
    spec=importlib.util.spec_from_file_location('previous_grammar',path)
    old=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    assert old.layout is current.layout is layout
    assert old.solver is current.solver and old.truth is current.truth
    delta=Path(current.__file__).read_text().splitlines(keepends=True)
    skip=[line for line in delta if 'work.rstrip(' in line and 'removesuffix' in line]
    assert len(skip)==1 and path.read_text()==''.join(line for line in delta if line not in skip)
    ui=jobs.interface()
    pr=cfg.HROOT/'program.json'
    package=cfg.read(pr)
    bh=cfg.RUN/'seals/blind.json'
    rec=cfg.read(cfg.RUN/'audit/blind.json')
    assert rec['seal']==cfg.hashfile(bh) and rec['requests']==2112
    raw=cfg.read(bh)['rows']
    assert len(package)==576 and len(raw)==2112
    assert cfg.hashfile(pr)==cfg.read(HOME/'cache-protocol.json')['inputs']['program.json']
    notes=cfg.read(cfg.COLD/'blocks.json')
    counters=defaultdict(Counter); styles=defaultdict(Counter)
    reasons=Counter(); prepost=Counter(); paired=defaultdict(list); all_counts=Counter()
    ok=set()
    for key,r in package.items():
        cell=raw[jobs.qid(key)]['row']
        ids=cell['ids']; q=r['question']
        d=layout.note(ui,ids)
        assert d==notes[key]
        ref=d['kind']=='Reference'
        val=ref and d['value']==r['gold']
        v0=old.verify_trace(ui,q,ids)
        v1=current.verify_trace(ui,q,ids)
        if v0!=v1:
            assert v0=='empty_step'
            t=ui.decode(ids[:-1])
            assert re.match(r'^[ \t]*Work:[^\n]*;[ \t]*\n',t)
        if v1=='ok':
            assert val and cell['stop']=='EOS'
            ok.add(key)
        assert v0!='ok' or v1=='ok'
        score=dict(views=1,ref=int(ref),right=int(val),old_ok=int(v0=='ok'),ok=int(v1=='ok'),
                   single_semicolon_gain=int(v0!='ok' and v1=='ok'),
                   right_but_rejected=int(val and v1!='ok'),capped=int(cell['stop']=='CAP'))
        paired[r['root']].append((r['family'],score))
        reasons[v1]+=1; prepost[v0+'->'+v1]+=1
        for dst in (all_counts,counters[r['family']],styles[r['style']]): dst.update(score)
    assert len(paired)==288 and len(counters)==12 and len(styles)==4
    for z in paired.values():
        assert len(z)==2 and z[0][0]==z[1][0]
        for t in ('right','ok'):
            k='both_'+t
            for dst in (counters[z[0][0]],all_counts):dst[k]+=int(all(y[t] for _,y in z))
    assert sum(v['views']==48 for v in counters.values())==12
    assert all_counts['ok']==len(ok)
    return dict(phase='training_only',blind_seal=cfg.hashfile(bh),program=cfg.hashfile(pr),current=cfg.hashfile(current.__file__),
        previous=cfg.hashfile(path),same_tapes=True,old_prompt_counterfactual=False,task_view_sha=cfg.idh(sorted(ok)),total=all_counts,
        by_family=counters,by_style=styles,reasons=reasons,cross=prepost)

if __name__=='__main__':
    dest=HOME/'analysis/trace_account.json'
    x=run()
    if dest.exists():assert cfg.read(dest)==x
    else:cfg.write(dest,x)
    print(cfg.compact(x['total']))
