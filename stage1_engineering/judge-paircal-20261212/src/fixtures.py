"""Static tests use constants, input hashes and synthetic tensors only. No optimizer step."""
from preflight import *
from panels import read_gate,public_gate,closed_gate,pool_gate,score,diverse,outcome,lower,public_set
import unittest,subprocess,tempfile,random,copy
from unittest.mock import Mock

def ts(text):return pp.encode(text)+[151645]
def digits(x,y):
    rows=torch.zeros((2,152064),dtype=torch.bfloat16)
    rows[0,x+15]=20;rows[1,y+15]=20
    return rows
def record():
    x=[6,7,2,3];m=[1,0,1,1];p=list(range(4))
    b=dict(pair='fixture',order='AB',physical_sha=layout_binding(x,m,p),tokenizer='fixture',base='fixture',protocol='fixture',batch=1,runtime='cpu',capacity=8192,stage='cache')
    ids=ts('Substantial difference.\nScore A: 4\nScore B: 2')
    return b,(x,m,p),bound_row(b,ids,'EOS',digits(4,2))
class Tests(unittest.TestCase):
    def test_frozen_inputs(self):
        r=read(D/'protocol-draft.json')
        self.assertFalse(r['launch_allowed'])
        self.assertEqual(file(Q/'protocol-draft.json'),PAIR)
        self.assertEqual(r['interface']['prompt']['instruction'],pp.PROMPT)
        self.assertEqual([pp.encode(str(i)) for i in range(6)],[[k] for k in range(15,21)])
        self.assertTrue(all(file(R/f)==s for f,s in r['pins'].items()))
        self.assertEqual(len(read(D/'inputs/train-layouts.json')),5925)
        self.assertEqual(len(read(D/'inputs/eval-layouts.json')),1276)
    def test_both_marks(self):
        for text in ['Score A: 0\nScore B: 5','Noted. Score A:4. Score B: 3!','Score A: 0 Score B: 5']:
            k=ts(text)
            self.assertEqual(parse(k,'EOS')['at'],list(pp.read_marks(k)))
        self.assertEqual(parse(ts('Score A: 0 Score B: 5'),'EOS')['body'],0)
    def test_fail_closed(self):
        for text in ('','Score A: 0','Score B: 5 Score A: 1','Score A: 1 Score B: 4 Score B: 2',
                     'Score A: 5.2 Score B: 4','score A: 5 Score B: 4','Score A: 2 Score B: 6'):
            self.assertIsNone(parse(ts(text),'EOS'))
        with self.assertRaises(ValueError):parse(ts('x'),'CAP')
        with self.assertRaises(ValueError):parse([151645,1,151645],'EOS')
        self.assertIsNone(parse([51]*224,'CAP'))
        seq=pp.encode(' Score A: 3 Score B: 5')
        self.assertEqual(parse([44]*(224-len(seq))+seq,'CAP')['at'][1],223)
    def test_token_binding(self):
        b,_,c=record()
        self.assertTrue(identical(c,copy.deepcopy(c),b,digits(4,2)))
        changed=digits(4,2);changed[1,26]=.125
        with self.assertRaises(ValueError):identical(c,c,b,changed)
        with self.assertRaises(ValueError):identical(c,c,{**b,'order':'BA'},digits(4,2))
        with self.assertRaises(ValueError):identical(c,c,b,digits(2,4))
        with self.assertRaises(ValueError):bound_row({**b,'batch':2},ts('x'),'EOS',None)
    def test_positions(self):
        _,i,r=record();c=r['data'];(x,m,p),loc=teacher_input(i,c)
        a,b=c['coords']['at'];n=len(i[0])
        self.assertEqual(x,i[0]+c['ids'][:b])
        self.assertEqual(loc,[n+a-1,n+b-1])
        self.assertEqual(x[loc[0]+1],19)
        self.assertEqual(loc[1],len(x)-1)
        (z,_,_),w=teacher_input(i,c,'open_kl')
        self.assertEqual(len(w),c['coords']['body'])
        self.assertLess(w[-1],loc[0])
        self.assertEqual(w[0],n-1)
        self.assertTrue(verify_input(((x,m,p),loc),((x,m,p),loc)))
        for bad in [((x,m,p),[loc[0]+1,loc[1]]),((x,m,p[:-1]+[0]),loc),((x,m[:-2]+[0,1],p),loc)]:
            with self.assertRaises(ValueError):verify_input(((x,m,p),loc),bad)
    def test_joint_project(self):
        _,i,r=record();xm,ij=teacher_input(i,r['data'])
        class Stub:
            def __call__(self,**kwargs):
                n=kwargs['input_ids'].shape[1]
                y=torch.arange(n).view(1,n,1)[:,-kwargs['num_logits_to_keep']:]
                return type('Obj',(),dict(logits=y))()
        self.assertEqual(teacher_project(Stub(),xm,ij,'cpu').flatten().tolist(),ij)
    def test_order_separate_not_averaged(self):
        f=digits(5,0);r=digits(5,0)
        self.assertEqual(float(order_loss(f,0,'AB')),float(order_loss(r,1,'BA')))
        self.assertLess(float(order_loss(f,0,'AB')),.01)
        self.assertGreater(float(order_loss(r,0,'BA')),4.9)
        separate=(order_loss(f,0,'AB')+order_loss(r,0,'BA'))/2
        self.assertGreater(float(separate),math.log(2)+1.5)
        self.assertEqual(float(order_loss(f,0,'AB')),float(order_loss(f.flip(0),0,'BA')))
        self.assertAlmostEqual(float(utility(f)[0]),pp.read_row(f[0].double().numpy(),20,3)[0])
    def test_two_KL(self):
        anchor=digits(2,4)
        self.assertEqual(float(full_kl(anchor.clone(),anchor)),0.)
        self.assertGreater(float(full_kl(digits(1,5),anchor)),0.)
        with self.assertRaises(ValueError):full_kl(anchor[:,:20],anchor[:,:20])
    def test_program_mask(self):
        a=dict(digits=[5,4],u=[4.75,4.4],body='Response A is correct. Response B is incorrect.')
        b=dict(digits=[2,2],u=[2.01,2],body='The second response is right.')
        f=lambda x,y:eligibility('program',0,x,y,'12','7')
        self.assertEqual(f(a,b),[])
        self.assertEqual(eligibility('program',1,b,a,'12','7'),[])
        self.assertIn('BA/inverted_digit',f(a,dict(b,digits=[3,2])))
        self.assertIn('AB/inverted_digit',f(dict(a,digits=[3,4]),b))
        self.assertIn('nonpositive_signed_delta',f(dict(a,u=[2,2]),dict(b,u=[2,2])))
        self.assertIn('BA/false_called_correct',f(a,dict(b,body='Response A is correct.')))
        self.assertEqual(eligibility('human',0,b,a),[])
        for k in ('human','program'):self.assertEqual(eligibility(k,0,None,b),['MASK_FORMAT'])
    def test_qualitative(self):
        for t in ['Response A is wrong.', 'Response B is accurate.', 'The correct answer is 7.',
                  '12 is not correct.', 'Both responses are correct.', 'Answer B is better.','7 rather than 12','']:
            self.assertTrue(veto(t,0,'12','7'),t)
        for t in ['Response B is not correct.','The correct answer is 17.', 'Response A is not wrong.','The correct answer is 7.5.']:
            self.assertFalse(veto(t,0,'12','7'),t)
        self.assertTrue(veto('The correct label is Green.',1,'Blue','Green'))
    def test_loop_gate(self):
        _,h,*_=info();mini,hold=mini_slots(h)
        self.assertEqual(len(set(sum(mini,[])+hold)),160)
        self.assertEqual(sum(mini,[])+hold,sorted(h)[:160])
        for i in range(1,65):
            rows=micro_terms(i,h)
            self.assertEqual([(k,o) for k,o,_,_ in rows],[(k,o) for k in mini[i-1] for o in ORDERS])
            self.assertTrue(all(w==F(*h[k]['weight'])*F(11,80) for k,o,j,w in rows))
        b={(k,o):dict(digits=[4,2],u=[4,2] if o=='AB' else [2,4]) for k in hold for o in ORDERS}
        tr={(key,o):b[hold[0],o] for key in sum(mini,[]) for o in ORDERS}
        self.assertTrue(pre_cache_gate(tr,b,b)['bulk_allowed'])
        self.assertFalse(pre_cache_gate({**tr,next(iter(tr)):None},b,b)['bulk_allowed'])
        tr.pop(next(iter(tr)))
        with self.assertRaises(ValueError):pre_cache_gate(tr,b,b)
        a=copy.deepcopy(b)
        for key in list(a)[:9]:a[key]['digits']=[2,2]
        self.assertTrue(loop_gate(b,a,hold)['passed'])
        a[list(a)[10]]['digits']=[3,3]
        self.assertFalse(loop_gate(b,a,hold)['passed'])
        for fail in (None,dict(digits=[4,2],u=[4,2]),dict(digits=[3,3],u=[3,3])):
            a=b.copy();a[hold[0],'BA']=fail
            self.assertFalse(loop_gate(b,a,hold)['passed'])
        self.assertTrue(loop_gate({**b,(hold[0],'BA'):b[hold[0],'AB']},b,hold)['passed'])
    def test_kl_active(self):
        _,h,p,_,_,d,_=info()
        active=set(sorted(p)[::2])
        kl=program_anchors(active,p,d)
        self.assertTrue(all(x.split('/')[0] in active for x in kl))
        self.assertEqual(len(kl),48)
        self.assertEqual(len({p[t.split('/')[0]]['source'] for t in kl}),24)
        self.assertEqual([v.split('/')[-1] for v in kl],list(ORDERS)*24)
        with self.assertRaises(ValueError):program_anchors(sorted(active)[:23],p,d)
    def test_diagnostic_tape(self):
        from rescore import remeasure,fixed_input,diagnostic
        self.assertEqual(read(D/'checks/tapes.json')['positions'],2552)
        b,layout,x=record()
        c=x['data'];ids=c['ids']
        item=dict(ids_sha=pp.tid_hash(ids),coords=c['coords']['at'],physical=b['physical_sha'],stop='EOS')
        self.assertEqual(fixed_input(item,ids,layout),teacher_input(layout,c,'BT'))
        with self.assertRaises(ValueError):fixed_input(item,ids[:-1],layout)
        m=remeasure(digits(0,5));self.assertGreater(m[1]['u3'],m[0]['u3'])
        with self.assertRaises(ValueError):diagnostic({}, {},hashobj({}),{'closed'})
    def test_software_diagnostic_identity(self):
        from rescore import diagnostic
        tape=read(D/'inputs/diagnostic-index.json')
        archive={v['pair_id']+'/'+v['order']:v['marks'] for path in (Q/'formal/formal-readouts.json',U/'readouts.json') for v in read(path).values()}
        fixed={k:dict(binding=hashobj(tape[k]),marks=x) for k,x in archive.items()}
        out=diagnostic(archive,fixed,hashobj(archive),{'closed','public','old_pool','diverse','anchor'})
        self.assertTrue(out['diagnostic_only'])
        for item in out['by_temperature'].values():
            for field in ['raw_to_fixed','fixed_to_live']:
                self.assertEqual(set(item[field].values()),{0.})
        self.assertEqual(out['by_temperature']['u3']['totals'][1],read(D/'checks/control.json'))
    def test_debias(self):
        self.assertEqual(pair([4,1],[3,4])['delta'],2)
        self.assertEqual(pair([3,4],[4,1])['delta'],-2)
        self.assertEqual(pair([4,1],[4,1])['order_class'],'opposite')
        self.assertEqual(pair([1,1],[4,1])['order_class'],'tie')
        self.assertIsNone(pair(None,[4,1])['delta'])
    def test_safety(self):
        g=guard();blocked=set(read(REV/'exclusions.json')['excluded_direction_ids'])
        self.assertFalse(blocked&set(g.index))
        fake=Mock()
        for k in blocked:
            with self.assertRaises(PermissionError):g.dispatch('cache',k,'fake','',[],fake)
        fake.assert_not_called()
        safe=next(k for k,(u,i) in g.index.items() if u['cohort']=='sealed')
        with self.assertRaises(PermissionError):pair_access(g,'program','x',[safe,'fake'],'q',['x','y'])
        h=next(k for k,(u,i) in g.index.items() if u['cohort']=='human')
        with self.assertRaises(PermissionError):g.dispatch('cache',h,'wrong','',[],fake)
        fake.assert_not_called()
    def test_schedule(self):
        blocks,h,p,anchors,*_=info()
        chosen=set(sorted(h)[:4535]);views=set(sorted(p)[:751])
        sched,co=make_plan(chosen,views)
        self.assertEqual(co['program']*2*751,F(1,5)*1277)
        self.assertEqual(co['human'],F(11,160))
        self.assertEqual(sum(co[k]*n for k,n in [('open_kl',426),('program_kl',212),('dialogue',639)]),F(1,4)*1277)
        for old,new in zip(blocks,sched):
            same=list(terms(new,co))[:-1]
            self.assertEqual([(x[1],x[2]) for x in same],[(x['key'],o) for x in new['terms'] for o in ORDERS])
            self.assertTrue(all(x[3:]==y[3:] for x,y in zip(same[::2],same[1::2])))
            hu=[x['key'] for x in new['terms'] if x['kind']=='human']
            self.assertEqual(hu,[f"{x['position']:04d}" for x in old['human'] if f"{x['position']:04d}" in chosen])
            self.assertEqual([x['key'] for x in new['terms'] if x['kind']=='program'],[r['view'] for r in old['program'] if r['view'] in views])
        for bad,pr in [(set(sorted(h)[:4534]),views),(chosen,set()),(chosen|{'x'},views)]:
            with self.assertRaises(ValueError):make_plan(bad,pr)
    def test_stream_values(self):
        r=dict(terms=[dict(kind='program',key='v',weight=[1,1],winner=0)],anchor=['dialogue','k'])
        val=list(losses(r,{'program':F(1,2),'dialogue':1},lambda k,o:digits(5,0),lambda k,o:(digits(3,3),digits(3,3))))
        self.assertEqual([k for k,_ in val],['program','program','dialogue'])
        self.assertGreater(float(sum(v for _,v in val)),2)
    def test_numerical(self):
        def make(f,r):
            record=dict(exact=True,bound=True,max_dZ=.0003)
            for t in ('T1','T3'):
                record[t]=dict(incremental=[[f,0],[0,f]],full=[[0,r],[r,0]])
            return record
        l=numerical([make(.2,.1)])['limits']
        self.assertTrue(numerical([make(l['T1'][0],.03)],l)['passed'])
        self.assertFalse(numerical([make(.31,.001)],l)['passed'])
        with self.assertRaises(ValueError):numerical([dict(make(.01,0),exact=False)],l)
        with self.assertRaises(ValueError):numerical([dict(make(.01,0),max_dZ=.0011)],l)
    def test_selection(self):
        _,h,p,_,f,_,_=info()
        r=read(D/'inputs/train-layouts.json')
        data={k:dict(kind=x['kind'],source=p[k]['source'] if k in p else k,qsha=x['question'],length=x['physical'],margins={'T1':[.1]*3,'T3':[.2]*3}) for k,x in r.items()}
        t=select(data,f['human']+f['program'])
        self.assertEqual((len(t['cal']),len(t['witness'])),(256,64))
        self.assertEqual(len({data[k]['source'] for k in t['cal']+t['witness']}),320)
    def test_public(self):
        v=[61,47,141,8,.001,-.07999,-.02999,259,54]
        self.assertTrue(public_gate(*v))
        for i,x in enumerate([60,46,140,7,0.,-.08,-.03,258,55]):
            args=v.copy();args[i]=x;self.assertFalse(public_gate(*args))
        self.assertEqual(lower([True]*272,[True]*272),0)
    def test_closed(self):
        a=[168,84,84,42,68,0]
        self.assertTrue(closed_gate(*a))
        self.assertFalse(closed_gate(167,84,84,42,67,0))
        for i in (1,2,3):
            x=a.copy();x[i]-=1;self.assertFalse(closed_gate(*x))
    def test_pool(self):
        a=[6,157,63,12,116,78,15,29]
        self.assertTrue(pool_gate(*a))
        self.assertTrue(pool_gate(6,157,65,13,116,80,16,29))
        for i,t in enumerate([5,158,62,13,115,77,16,28]):
            v=a.copy();v[i]=t;self.assertFalse(pool_gate(*v))
        self.assertTrue(outcome(False,True,True)=='STOP_SCIENTIFIC')
        self.assertEqual(outcome(True,True,True,False),'INCOMPLETE')
        self.assertEqual(outcome(True,True,True,True,False),'MODEL_INSTRUMENT_FAIL')
        slots=[dict(chars=2600 if i==0 else 100,strip_sha=str(i),nonblank=True) for i in range(7)]
        r=pp.group_stats({(a,b):float(b-a) for a,b in pp.EDGES},slots)
        self.assertEqual(r['constrained'],[1,6]);self.assertTrue(r['both_wide']);self.assertFalse(r['legal'])
    def test_health(self):
        for k,n,m in [('closed',768,730),('public',544,518),('anchor',8,8),('pool',630,599),('diverse',386,367)]:
            self.assertTrue(read_gate(k,n,m,[.50]+[1]*(2*m-1)))
            self.assertFalse(read_gate(k,n,m-1,[1]*(2*m-2)))
            self.assertFalse(read_gate(k,n,m,[.49]+[1]*(2*m-1)))
    def test_drift(self):
        def good(o):
            return dict(u=[4,1] if o=='AB' else [1,4],digits=[4,1] if o=='AB' else [1,4],body='Ok.')
        r=[dict(id=str(i),order=o,winner=0,kind='human' if i<16 else 'program',length_delta=8,edit=.5,before=good(o),after=good(o),gold=9,foil=7) for i in range(32) for o in ORDERS]
        self.assertTrue(gate_drift(r)['passed'])
        for v in r[-8:]:v.update(edit=.51)
        self.assertFalse(gate_drift(r)['passed'])
        for v in r:v.update(edit=0.)
        for v in r[-4:]:v['after']=good('BA' if v['order']=='AB' else 'AB')
        self.assertFalse(gate_drift(r)['passed'])
    def test_gradient_alarm(self):
        flag=lambda x:gradient_review([.2]*32,[-.25],[.24]*x+[1.]*(32-x),positive_bt=True,finite=True,sat_pairs=0,sat_has_gradient=False)
        self.assertFalse(any(flag(23).values()));self.assertTrue(flag(24)['clip_dominates'])
    def test_archive(self):
        x=read(D/'checks/control.json')
        self.assertEqual(x['closed'][:4],[100,41,49,27])
        self.assertEqual(x['public_correct'],208)
        self.assertEqual(x['pool'],[5,268,60,13,92,102,10,30])
        self.assertEqual(x['diverse']['default']['flips'],101)
        self.assertEqual(x['public'][4:], [0.,-.0625,0.,272,69])

    def test_actual_dual_archive(self):
        from panels import terminal
        z=read(D/'inputs/eval-layouts.json')
        rec={}
        for path in (Q/'formal/formal-readouts.json',U/'readouts.json'):
            for v in read(path).values():
                i,o=v['pair_id'],v['order']
                rec[i,o]=dict(verified=True,physical_sha=z[i]['layout'][o],marks=v['marks'] or None)
        t=terminal(rec)
        self.assertTrue(all(t['health'].values()))
        self.assertEqual(t['primary'],read(D/'checks/control.json'))
        self.assertEqual(t['route'],'STOP_SCIENTIFIC')
        rec.pop(next(iter(rec)))
        self.assertEqual(terminal(rec)['route'],'INCOMPLETE')
    def test_hard_witness(self):
        by={};neg=[]
        for i in range(96):
            t=dict(incremental=[[2.,0],[0,2.]],full=[[1.9,0],[0,1.9]])
            by[i]=dict(key=i,kind='human' if i%2 else 'program',exact=True,bound=True,max_dZ=.0001,
                       T1=t,T3=t,set='fixed' if i<32 else 'new')
        for k in ('program','human'):
            for b in range(4):
                for mark in 'AB':neg.append(dict(kind=k,bin=b,mark=mark,reject_full=True,reject_incremental=True,native_row_changed=True))
        controls={k:neg for k in ('late_token','wrong_mask','wrong_rope')}
        lim={'T1':[.1,.2],'T3':[.05,.05]}
        self.assertTrue(calibrated_gate(lim,hashobj(lim),list(by.values()),controls)['passed'])
        neg[0]['reject_full']=False
        with self.assertRaises(ValueError):calibrated_gate(lim,hashobj(lim),list(by.values()),controls)
    def test_no_protocol_leak(self):
        with self.assertRaises(PermissionError):restrict_stage([D],[])
        with self.assertRaises(PermissionError):restrict_stage([D/'inputs'],[])
        with self.assertRaises(PermissionError):restrict_stage([R],[])
    def test_cold_restore(self):
        with tempfile.TemporaryDirectory(dir=D/'checks') as tmp:
            par=torch.nn.Parameter(torch.tensor([1.,-2.]))
            opt=torch.optim.AdamW([par],lr=5e-5);opt.state[par].update(step=torch.tensor(64.),exp_avg=torch.ones(2),exp_avg_sq=torch.ones(2)*3)
            rng=torch.Generator().manual_seed(79);torch.manual_seed(22);random.seed(32);np.random.seed(44)
            lineage={k:hashobj(k) for k in ('protocol','initial_adapter','schedule','greedy_replay','active_masks','kl_anchors')};cursors={'open_kl':22,'program_kl':10,'dialogue':32}
            p,h=commit(tmp,64,{'v':par},opt,rng,lineage,cursors)
            expected=[torch.rand(3).tolist(),torch.rand(3,generator=rng).tolist(),random.random(),float(np.random.rand())]
            code="""from pc_checkpoint import restore,torch,Path,json,np; import sys,random
p,h,lin,cur=sys.argv[1:];w=torch.nn.Parameter(torch.zeros(2));o=torch.optim.AdamW([w],lr=.1);g=torch.Generator()
i=restore(Path(p),h,json.loads(lin),json.loads(cur),{'v':w},o,g);assert i==65 and w.tolist()==[1.,-2.] and o.state[w]['exp_avg_sq'].tolist()==[3.,3.] and o.param_groups[0]['lr']==5e-5
print(json.dumps([torch.rand(3).tolist(),torch.rand(3,generator=g).tolist(),random.random(),float(np.random.rand())]))"""
            out=subprocess.check_output([sys.executable,'-B','-c',code,str(p),h,json.dumps(lineage),json.dumps(cursors)],cwd=D/'src',text=True)
            self.assertEqual(json.loads(out),expected)
            with self.assertRaises(ValueError):restore(p,h,{**lineage,'schedule':'corrupt'},cursors,{'v':par},opt,rng)
            with self.assertRaises(ValueError):restore(p,h,lineage,{**cursors,'program_kl':11},{'v':par},opt,rng)
            with self.assertRaises(ValueError):commit(tmp,128,{'v':par},opt,rng,lineage,{'open_kl':64,'dialogue':64})
            (p/'state.pt').write_bytes(b'damaged')
            with self.assertRaises(ValueError):restore(p,h,lineage,cursors,{'v':par},opt,rng)

    def test_kernel_isolation(self):
        with tempfile.TemporaryDirectory(dir=D/'checks') as tmp:
            d=Path(tmp);a=d/'allowed';b=d/'private';a.mkdir();b.mkdir();(a/'safe').write_text('safe');(b/'canary').write_text('private')
            src="""from isolation import confine;from pathlib import Path;import sys,socket
d=Path(sys.argv[1]);abi=confine([d/'allowed'],[d/'private/canary']);assert (d/'allowed/safe').read_text()=='safe'
try: socket.socket().connect(('127.0.0.1',1))
except PermissionError: pass
else: raise AssertionError('network')
print(abi)"""
            abi=subprocess.check_output([sys.executable,'-B','-c',src,str(d)],cwd=S/'src',text=True)
            self.assertGreaterEqual(int(abi),1)

if __name__=='__main__':
    hard(os.environ.get('CUDA_VISIBLE_DEVICES')=='' and not torch.cuda.is_initialized())
    torch.set_num_threads(1)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    hard(not torch.cuda.is_initialized())
    write('checks/static.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),
        protocol_sha256=file(D/'protocol-draft.json'),cpu_only=True,live_gpu_witness=False,cache_generations=0,optimizer_updates=0,external_api=0))
    sys.exit(0 if result.wasSuccessful() else 1)



