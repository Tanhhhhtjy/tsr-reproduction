"""Version, prompt, data, lease and negative gate controls. Only local metadata and authorized training-side data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs, gates, layout, coordinates, truth
from program import norm
def check():
    clear_devices()
    old=D.parent/'d3'; now=FIT/'v4r'; prior=FIT/'v4'
    pins={folder.name:hashfile(folder/'protocol.json') for folder in [old,prior,D,now]}
    assert pins['d3']=='1aeb8dcae9fef06bae23a23a10117d2817bb2edb29f70a66e54236763d2c1963'
    assert pins['v4']=='b12468db058621a4334045abcf231a9652487d7f24298d7cebd9ce03c866498f'
    p=verify_pin()
    assert p['D4_data']['seed']==SEED=='BlindCheck-Cal/D4/training-only/20261229/v4r'
    base=read(old/'protocol.json')
    assert p['gates']=={**base['gates'],'G1':{**base['gates']['G1'],'min_mixed_focus':14,'mixed_n':16}}
    oldf,newf=(read(f/'protocol.json')for f in (prior,now))
    for attr in ['caps','decode','objective','optimizer','model','origin','protected','uuid']:
        assert p[attr]==base[attr]==oldf[attr]==newf[attr],attr
    for attr in ['admission','measurement','quota','schedule','eligibility','release','require']:
        assert oldf[attr]==newf[attr],attr
    assert newf['d4']==pins['d4'] and p['lease']==newf['lease']
    assert p['lease']['observe_seconds']==300 and 'time.monotonic()+300;released_sock' in (HERE/'lease.py').read_text()
    prompt=layout.PROMPTS
    assert {k for k,h in base['prompts'].items() if th(prompt[k])!=h}=={'Q'}
    assert p['prompts']==newf['prompts']=={k:th(t)for k,t in prompt.items()}
    assert prompt['Q']==SPEC.read_bytes().split(b'\n'+b'\x60'*3+b'text\n')[1].split(b'\n'+b'\x60'*3)[0].decode()
    shared={}
    for src,dst,names in [(old/'private',PRIV,['witness-human','discard-human','general','dialogue-rows']),
                         (prior/'private',now/'private',['people','reserves','monitor','program','near-kept','near-teachers','reused-extractions','program-teachers'])]:
        for k in names:
            assert hashfile(src/(k+'.json'))==hashfile(dst/(k+'.json')),k
            shared[k]=hashfile(dst/(k+'.json'))
    a,c=[read(x/'PERMANENT_EXCLUSIONS.json')for x in (old,D)]
    assert c['predecessor']['sha256']==hashfile(old/'PERMANENT_EXCLUSIONS.json')
    for k,data in a.items():
        if type(data)==list:
            assert set(data)<=set(c[k])
    seen=set(a['normalized_text_sha256'])
    assert len(seen)==719 and len(set(c['normalized_text_sha256']))==1103
    xx,hum,yy,hp=jobs.corpus()
    assert len(xx)==len(yy)==96 and len(hum)==16 and len(hp)==48
    roots,ids=set(),set()
    for group in [xx,yy]:
        corpus={th(norm(t)) for row in group.values() for t in [row['question'],*row['candidates']]}
        r={row['root'] for row in group.values()}
        assert len(corpus)==192 and not corpus&seen and not r&roots and len(r)==48
        assert not r&set(a['program_roots']) and not set(group)&set(a['program_views'])
        roots|=r;ids.update(group);seen.update(corpus)
        assert all(truth.parse(row['question'])['value']==row['gold']for row in group.values())
    assert seen==set(c['normalized_text_sha256']) and len(ids)==192
    assert roots.isdisjoint(z['root']for z in read(now/'private/program.json').values())
    assert len(set(row['question_sha']for row in (list(hum.values())+list(hp.values()))))==64
    ui=jobs.interface()
    xn=ui.enc(prompt['Q'])
    assert ui.decode(xn)==prompt['Q']
    n=0
    for k in range(17):
        for i,j,h in [(40,86,1),(39,86,1),(40,85,1),(40,86,2)]:
            assert all(gates.g1(i,j,h,k).values())==(i>=40 and j>=86 and h<=1 and k>=14)
            n+=1
    fixtures=['Focus: Correct tone and word limit.','Work: solve\nReference: 3','Focus: ','Focus: text\nReference: 3','Focus: text\nextra','Anything else']
    for raw,expected in zip(fixtures,['Focus','Reference','none','none','none','none']):
        tape=ui.enc(raw)+[151645]
        a0=layout.note(ui,tape)
        assert a0['kind']==expected and coordinates.independently_extract(ui,tape)==a0['ids']
    summary=dict(pins=pins,C_and_B_unchanged=True,Q_only_change=True,Q_tokens=len(xn),Q_sha=p['prompts']['Q'],
          gate_controls=n,marker_cases=len(fixtures),protocol_changes=['new D4 seed and isolation','Q','extra mixed Focus 14/16 at G1','300 second read-only return check'],
          prior_normalized=719,added=384,merged=1103,program_source_overlap=0,new_program_views=len(ids),reused=shared,
          budget_s=2100,max_segments=6,old_aggregate={name:hashfile(D.parent/name)for name in ['D3_REPORT.md','D3_SUMMARY.json','FIT_REPORT.md','FIT_SUMMARY.json']},
          no_d3_program_generation=True,actual_panel_reads=0)
    write(D/'analysis/continuity.json',summary)
    print(compact({k:v for k,v in summary.items()if k not in ['reused','old_aggregate']}))
if __name__=='__main__':check()
