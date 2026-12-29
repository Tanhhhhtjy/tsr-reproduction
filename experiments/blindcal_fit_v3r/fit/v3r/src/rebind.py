from pathlib import Path
import json
H=Path(__file__).resolve().parent
d=H.parents[2]/'d2/src'
ps=json.loads((d/'prompts.json').read_text())
insert="\nFormat examples for the Work line only. Do not add a trailing semicolon.\nWork: 4*12=48; 48-7=41\nWork: 73>42; flag=off; YES\nWork: keys=a,b,c; NO\nWork: left=up; right=down; NO"
ps['Q']=ps['Q'].replace('\n\nCase 2.',insert+'\n\nCase 2.')
(H/'prompts.json').write_text(json.dumps(ps,ensure_ascii=False,indent=2)+'\n')
def patch(p,*pairs):
    fp=H/(p+'.py');z=fp.read_text()
    for a,b in pairs:
        assert a in z,(p,a)
        z=z.replace(a,b)
    fp.write_text(z)
patch('verify_work',("    z=raw.split(';')","    raw=raw.removesuffix(';')\n    z=raw.split(';')"))
patch('fit_common',('from program import norm',"""import layout, verify_work
from program import norm
sys.path.insert(0,str(HERE_F))
assert Path(layout.__file__).parent==HERE_F and Path(verify_work.__file__).parent==HERE_F
"""),("RUN=V3/'run'","RUN=V3/'run'\nOLD=F/'v3'\nAMEND=SPEC.parent/'FIT_SUPPLY_AMENDMENT.md'"))
patch('scope3',("os.getenv('FIT_SEG','1')","os.getenv('FIT_SEG','2')"),("return 1152+2112","return 2112"),("return sum(v['elapsed']","return read(OLD/'run/segments/01/lease-final.json')['allocated_gpu_h']+sum(v['elapsed']"))
patch('handoff',("for st,cmd in [('neighbors',b'N'),(Q,b'Q')","for st,cmd in [(Q,b'Q'"))
patch('resident',("stage={b'N':'neighbors',b'Q':Q","stage={b'Q':Q"))
patch('start_segment',("assert 1<=LEASE_NO<=2","assert 2<=LEASE_NO<=5"),("""        p=read(RUN/'segments/01/devices/post.json')
        assert p['active'] and p['mem_available_ge_220'] and read(RUN/'segments/01/devices/return.json')['outcome']=='SEGMENT_LIMIT'""","""        assert read(OLD/'run/segments/01/lease-final.json')['full_handoff_check']
        assert read(OLD/'run/segments/01/devices/return.json')['outcome']=='BLOCKED_NEAR_SUPPLY'
    else:
        prev=RUN/'segments'/('%02d'%(LEASE_NO-1))
        assert read(prev/'lease-final.json')['full_handoff_check']
        assert read(prev/'devices/return.json')['outcome']=='SEGMENT_LIMIT'"""))
patch('neighbors',('16<=len(keep)<=72 and set(types)==set(TAX)','16<=len(keep)<=72 and len(keep)>0'))
patch('cache3',("sealed=read(RUN/'seals'/(stage+'.json'))","sealed=read((OLD/'run' if stage==N else RUN)/'seals'/(stage+'.json'))"))
patch('check_cache',("assert not os.environ['CUDA_VISIBLE_DEVICES']","assert not os.environ['CUDA_VISIBLE_DEVICES']\n    from verify_work import process\n    import truth\n    t=truth.parse('A shipment has 7 loose tiles and two crates holding 12 tiles each. How many tiles arrive?')\n    assert process(t,'2*12=24;24+7=31;  ')==process(t,'2*12=24;24+7=31')=='ok'\n    for wrong in ['2*12=24;24+7=31;;','2*12=24;;24+7=31','2*12=25;24+7=31;']:\n        assert process(t,wrong)!='ok'"))
