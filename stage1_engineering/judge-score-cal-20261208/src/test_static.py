"""Run on CPU alone, using sealed inputs, in-memory fixtures and protected-path canaries."""
import copy
import os
import random
import subprocess
import tempfile
import unittest
from itertools import product
from tokenizers import Tokenizer
from safetensors import safe_open
from core import *
from replay import bt_layout,choose_batch,equal_teacher_forced
from checkpoint import commit,restore
from evaluate import closed_panel,public_panel,pool_panel,pool_thresholds,route
from drift import decide,edit_ratio,measure,fallback_anchors

def tokenizer():
    return Tokenizer.from_file(str(ENG/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'))
TOK=tokenizer()
dec=lambda seq:TOK.decode(seq,skip_special_tokens=False)
def tokens(s,eos=True):
    return TOK.encode(s,add_special_tokens=False).ids+([151645] if eos else [])
def binding(key='k',batch=1):
    return dict(key=key,batch=batch,layout=layout_signature([100,101,102],[1,0,1],[0,1,2]),model='fixture',tokenizer='fixture',instruction='original',runtime='cpu-fixture',context=8192)
def sample(body,digit,k):
    ids=tokens(body+' Score: '+str(digit));v=torch.zeros(152064);v[15+digit]=7
    return receipt(binding(k),ids,'EOS',v,dec)

class Tests(unittest.TestCase):
    def test_real_input_accounting(self):
        p=read(HOME/'protocol-draft.json');g=read(VERIFY/'checks/layout.json')
        self.assertEqual(p['status'],'CPU_REVIEW_READY_AWAIT_MAIN')
        self.assertEqual(p['model']['digit_ids'],[TOK.encode(str(i),add_special_tokens=False).ids[0] for i in range(6)])
        self.assertEqual(g['max_with_192'],{'human':5931,'program':1651,'held':1652,'original_public_pool':3469})
        self.assertEqual(p['fit']['masses'],dict(human='11/20',program='1/5',open_kl='3/20',dialogue='1/10'))
        self.assertEqual(p['cache']['unique'],12514)
        self.assertEqual(p['cache']['K8_draws'],0)
        self.assertTrue(all(sha(ROOT/f)==h for f,h in p['input_pins'].items()))

    def test_native_mark_and_body(self):
        for text,d in [('Check.\nScore: 4',4),('work Score: 0',0),('Score: 2. Next Score: 5',2),('No marker.',None),('score: 2',None)]:
            ids=tokens(text);z=spans(ids,'EOS',dec);self.assertEqual(z['score'],d)
            if d is not None:
                self.assertEqual(z['body'],text.split('Score:')[0])
                self.assertTrue(z['body'].startswith(dec(ids[:z['body_end']])))
        a=tokens(' Score: 3',False);ids=[80]*(192-len(a))+a
        self.assertEqual(spans(ids,'CAP',dec)['mark'],191);self.assertIsNone(spans([80]*192,'CAP',dec)['mark'])
        with self.assertRaises(ValueError):spans([80]*12,'CAP',dec)
        with self.assertRaises(ValueError):spans([151645,80,151645],'EOS',dec)

    def test_eligibility_and_veto(self):
        p=dict(id='v',keys=['x','y'],winner_slot=1)
        for w,l,expect in [(2,2,True),(1,0,False),(5,3,False),(3,0,True)]:
            dic={'y':sample('Under the rule the value is 5.',w,'y'),'x':sample('The posted result differs.',l,'x')}
            self.assertEqual(bind_program(p,dic,dec,'5','8')['active'],expect)
        for key,txt in [('y','The final answer is wrong.'),('x',"The target's final answer is correct."),('x','The correct answer is 8.')]:
            dic={'y':sample('Under the rule the value is 5.',4,'y'),'x':sample('Different.',0,'x')}
            dic[key]=sample(txt,4 if key=='y' else 0,key)
            self.assertFalse(bind_program(p,dic,dec,'5','8')['active'])
        dic['x']=receipt(binding('x'),tokens('No mark.'),'EOS',None,dec)
        self.assertFalse(bind_program(p,dic,dec,'5','8')['active'])
        with self.assertRaises(KeyError):bind_program(p,{},dec,'5','8')

    def test_schedule_mass_and_masks(self):
        blocks=read(DIRECT/'private/blocks.json');p=read(VERIFY/'data/train-pairs.json')
        safe={h['position'] for b in blocks for h in b['human'] if h['safety_mask']}
        self.assertEqual({h['row'] for b in blocks for h in b['human'] if not h['safety_mask']},{2045,7637,8237})
        anchors=[k for a in read(VERIFY/'checks/open-kl-anchors.json')['rows'] for k in a['directions']]
        keep={v['id'] for i,v in enumerate(p) if i%3!=0};rows=list(schedule(blocks,p,keep,safe,anchors));counts=Counter(x['kl'][0] for x in rows)
        self.assertEqual(counts,{'open_kl':638,'dialogue':639});self.assertEqual(len(rows),1277)
        self.assertEqual(sorted(k for r in rows for k in r['program']),sorted(keep))
        self.assertEqual([i for i,r in enumerate(rows) if r['views']],[(2*j+1)*1277//1152 for j in range(576)])
        self.assertEqual([h['position'] for r in rows for h in r['human']],list(range(5108)))
        self.assertEqual(sum(h['active'] for r in rows for h in r['human']),5105)
        self.assertEqual(len(set(r['kl'][1] for r in rows if r['kl'][0]=='open_kl')),96)
        self.assertEqual(len(set(r['kl'][1] for r in rows if r['kl'][0]=='dialogue')),24)
        alt=[str(i)+'-program' for i in range(48)]
        split=list(schedule(blocks,p,keep,safe,anchors,alt));stream_counts=Counter(r['kl'][0] for r in split)
        self.assertEqual(stream_counts,dict(open_kl=426,program_kl=212,dialogue=639))
        self.assertEqual([(r['step'],r['views'],r['program']) for r in split],[(r['step'],r['views'],r['program']) for r in rows])
        co=coefficients(len(keep),True);counts2={'human':1277,'program':len(keep),**stream_counts}
        self.assertEqual({k:c*counts2[k]/1277 for k,c in co.items()},{**MASS,'open_kl':Fraction(1,10),'program_kl':Fraction(1,20)})
        idx={v['id']:v for v in p}
        self.assertTrue(all({idx[i]['variant'] for i in r['views']}=={0,1} and {idx[i]['source'] for i in r['views']}=={r['source']} for r in rows if r['views']))
        for n in (1,len(keep),1152):
            coef=coefficients(n);units={'human':1277,'program':n,**counts}
            self.assertEqual({k:c*units[k]/1277 for k,c in coef.items()},MASS)
        self.assertEqual(sum(MASS.values()),1)
        with self.assertRaises(ValueError):coefficients(0)
        with self.assertRaises(ValueError):list(schedule(blocks,p,keep,set(sorted(safe)[:4849]),anchors))

    def test_cache_replay_and_layout(self):
        r=sample('Simple arithmetic.',3,'k');row=torch.zeros(152064);row[18]=7
        self.assertTrue(compare_online(r,copy.deepcopy(r),binding(),row,dec))
        for change in ('position','token','layout','row','stop'):
            z=copy.deepcopy(r);a=row.clone();b=binding()
            if change=='position':z['record']['coords']['mark']-=1
            elif change=='token':z['record']['ids'][0]+=1
            elif change=='layout':b['key']='unrelated'
            elif change=='row':a[1]+=.25
            else:z['record']['stop']='CAP'
            with self.assertRaises(ValueError):compare_online(r,z,b,a,dec)
        x,m,pos,j=bt_layout([100,101,102],[1,0,1],[0,1,2],r)
        self.assertEqual(x[3:],r['record']['ids'][:r['record']['coords']['mark']]);self.assertEqual(pos[-1],j)
        with self.assertRaises(ValueError):bt_layout([100,101,102],[1,1,1],[0,1,2],r)
        self.assertTrue(equal_teacher_forced(row,row))
        other=row.clone();other[15]=70
        self.assertFalse(equal_teacher_forced(row,other))

    def test_archive_real_score_row(self):
        d=PUBLIC.parent;key=next(r['key'] for r in read(d/'inputs/index.json') if r['group']=='closed')
        rc=read(d/'raw'/key/'receipt.json');fp=d/'raw'/key/'logits.safetensors'
        self.assertEqual(sha(fp),rc['raw_sha256'])
        z=spans(rc['output_ids'],rc['stop'],dec)
        with safe_open(str(fp),framework='pt',device='cpu') as h:row=h.get_slice('logits')[z['mark'],:]
        doc=read(d/'protocol-draft.json');b=dict(key=key,layout=rc['layout'],model=rc['base'],tokenizer=sha(ENG/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'),instruction=fingerprint(doc['instruction']),runtime=rc['protocol'],batch=1,context=4096)
        r=receipt(b,rc['output_ids'],rc['stop'],row,dec)
        with safe_open(str(fp),framework='pt',device='cpu') as h:again=h.get_slice('logits')[r['record']['coords']['mark'],:]
        self.assertTrue(compare_online(r,json.loads(json.dumps(r)),b,again,dec))
        self.assertAlmostEqual(float(expected_score(row)),read(ROOT/'analysis/judge-verify-then-score-20261206/tau-utilities.json')['closed|'+key][2],places=12)

    def test_batch_witness(self):
        fixture=read(VERIFY/'data/batch-witness.json');ks=[r['key'] for v in fixture.values() for r in v]
        def tape(k,b,i):
            v=dict(ids=[i,151645],stop='EOS',binding=binding(k,b),coords=dict(mark=None))
            return dict(record=v,sha256=fingerprint(v))
        ref={k:tape(k,1,80) for k in ks}
        trials={b:{k:tape(k,b,81 if j<n else 80) for j,k in enumerate(ks)} for b,n in [(2,0),(4,2),(8,3)]}
        self.assertEqual(choose_batch(fixture,ref,trials)[0],4)
        self.assertEqual(choose_batch(fixture,ref,{2:None,4:None,8:None})[0],1)
        del trials[8][ks[0]]
        with self.assertRaises(ValueError):choose_batch(fixture,ref,trials)

    def test_objectives_cpu_logits_only(self):
        s=torch.linspace(-1.,1.,152064);t=s.clone();student=t.repeat(2,1).requires_grad_()
        self.assertEqual(float(full_kl(student,student.detach().clone())),0.)
        s2=student.detach().clone();s2[:,3]+=5
        self.assertGreater(float(full_kl(student,s2)),0.)
        z=torch.zeros(152064,dtype=torch.float64,requires_grad=True)
        v=bt(z,z.detach());(grad,)=torch.autograd.grad(v,z)
        self.assertTrue(torch.isfinite(grad).all());self.assertEqual(grad.count_nonzero().item(),6)
        block=dict(human=[dict(active=True,position=0,weight=[1,2],winner_slot=0)],program=['p'],kl=['open_kl','k'])
        terms=dict(step_terms(block,{'p':dict(winner_slot=1,keys=['x','y'])},lambda k:z,lambda *args:(student,student.detach()),coefficients(1152)))
        self.assertEqual(set(terms),{'human','program','open_kl'})
        self.assertAlmostEqual(float(terms['human'].detach()),.55*.5/4*math.log(2))
        self.assertAlmostEqual(float(terms['program'].detach()),.2*1277/1152*math.log(2))

    def test_all_gate_boundaries(self):
        self.assertTrue(parent.closed([168,84,84,42],30,8,True))
        for j in range(4):
            n=[168,84,84,42];n[j]-=1;self.assertFalse(parent.closed(n,30,8,True))
        self.assertFalse(parent.closed([168,84,84,42],29,8,True))
        a=[4,65,49,146,232,.001,-.079,True]
        self.assertTrue(parent.public_gate(*a))
        for i in range(7):
            r=a.copy();r[i]=r[i]-1 if i<5 else (0 if i==5 else -.08)
            self.assertFalse(parent.public_gate(*r))
        valid=[6]*5+[7]*11
        self.assertTrue(pool_thresholds(valid,8,6,11,True))
        self.assertFalse(pool_thresholds([5]+[7]*15,8,6,11,True))
        for a,b,c in [(7,6,11),(8,5,11),(8,6,10)]:
            self.assertFalse(pool_thresholds(valid,a,b,c,True))
        self.assertFalse(pool_thresholds([6]*6+[7]*10,8,6,11,True))
        slots=[dict(nonblank=True,chars=2,strip_sha=str(i)) for i in range(7)]
        self.assertTrue(parent.pool_group(slots,[0,.30,.12,.10,.10,.1,.1])['wide'])
        slots[1]['chars']=2501
        self.assertIsNone(parent.pool_group(slots,[0,.30,.12,.10,.10,.1,.1])['pair'])
        self.assertTrue(parent.instrument([.9]*730+[None]*38,768,730))
        self.assertFalse(parent.instrument([.9]*729+[None]*39,768,730))
        for status in ('PASS','FAIL','INCOMPLETE','MODEL_INSTRUMENT_FAIL'):
            self.assertEqual(route({'CLOSED':status}),'MEASURE_REMAINING')
        self.assertEqual(route(dict(CLOSED='FAIL',PUBLIC='PASS',POOL='PASS')),'STOP_SCIENTIFIC')
        self.assertEqual(route(dict(CLOSED='PASS',PUBLIC='PASS',POOL='PASS')),'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY')

    def test_panel_reducers_fixture(self):
        views=[]
        # Synthetic IDs only. Match the frozen evaluation strata without opening new held labels.
        fam=['xor','majority','checksum','sheets','halfstock','join'];styles=['dual_front','dual_back','short','natural_cot'];obs={}
        for i in range(192):
            for j in range(2):
                keys=[f'{i}-{j}-{k}' for k in range(2)];obs[keys[0]]=(4,.99);obs[keys[1]]=(1,.99)
                views.append(dict(source=i,keys=keys,variant=j,style=styles[i%4],family=fam[i//32],winner_slot=0))
        base={k:(5-u,z) for k,(u,z) in obs.items()}
        self.assertTrue(closed_panel(views,dict(raw_verify=base,raw_D=base,Cal_D=base,terminal=obs))['scientific_pass'])
        rows=read(PUBLIC/'truth.json')['public'];obs={};c={r['id']:False for r in rows}
        for r in rows:
            for j,k in enumerate(r['keys']):obs[k]=(float(j==r['winner']),1.)
        anchors=[dict(keys=[f'{i}-a',f'{i}-b'],winner_slot=0) for i in range(4)]
        ax={k:(float(j==0),1.) for r in anchors for j,k in enumerate(r['keys'])}
        self.assertTrue(public_panel(rows,obs,anchors,ax,{'raw_D':c,'Cal_D':c,'raw_verify':c})['scientific_pass'])
        groups=[];pv={}
        for i in range(16):
            slots=[]
            for j in range(7):
                k=f'{i}-{j}';slots.append(dict(key=k,chars=6 if i<10 else 3000,nonblank=True,strip_sha=k));pv[k]=dict(u3=j/6,u1=j/6,z=1.)
            groups.append(dict(slots=slots))
        self.assertTrue(pool_panel(groups,pv)['scientific_pass'])

    def test_frozen_pool_structure(self):
        s=read(HOME/'checks/pool-structure.json')
        self.assertEqual(s['counts'],[7,2,3,1,5,0,6,0,6,3,0,2,0,0,7,0])
        self.assertEqual((s['feasible'],s['impossible']),(10,6))
        self.assertEqual(s['raw_verify_parent_tau3'],dict(legal=7,legal_wide=0,unfiltered_wide=1))

    def test_online_drift_and_single_remedy(self):
        self.assertEqual(edit_ratio([1,2],[1,3]),.5)
        m=dict(valid=64,large_program_edits=7,base_compatible=20,online_compatible=17,mean_length_changes={'human':8,'program':8})
        self.assertEqual(decide(m)['route'],'ALLOW_FROM_ZERO_ORIGINAL')
        self.assertEqual(decide(m,True)['route'],'ALLOW_FROM_ZERO_SPLIT')
        for diff in (dict(valid=63),dict(large_program_edits=8),dict(online_compatible=16),dict(mean_length_changes={'human':8.01,'program':0})):
            self.assertEqual(decide(dict(m,**diff))['route'],'RECHECK_SPLIT_FROM_ZERO')
            self.assertEqual(decide(dict(m,**diff),True)['route'],'STOP_D0_ZERO_FIT')
        witness=read(HOME/'checks/witnesses.json')['drift']
        pairs=witness['human']+[dict(p,gold='5',foil='8') for p in witness['program']]
        base={};live={}
        for p in pairs:
            for j,k in enumerate(p['keys']):
                ids=tokens('A brief check. Score: '+str(5-j*5))
                base[k]=dict(ids=ids,stop='EOS');live[k]=dict(ids=ids,stop='EOS',online_u3=4.-j,updated_on_cached_u3=4.-j)
        z=measure(pairs,base,live,dec)
        self.assertEqual(z['decision']['route'],'ALLOW_FROM_ZERO_ORIGINAL')
        self.assertEqual(z['metrics']['agreeing_pairs'],32)
        k=next(iter(live));live[k]=dict(live[k],ids=tokens('No marker.'),online_u3=None)
        self.assertEqual(measure(pairs,base,live,dec)['decision']['route'],'RECHECK_SPLIT_FROM_ZERO')
        train=read(VERIFY/'data/train-pairs.json');retained={p['id'] for p in train}
        dummy={k:{'record':{'coords':{'body_end':3}}} for p in train for k in p['keys']}
        held=set(live);extra=fallback_anchors(train,retained,dummy,held)
        self.assertEqual(len(set(extra)),48);self.assertFalse(held.intersection(extra))
        self.assertEqual(extra,fallback_anchors(list(reversed(train)),retained,dummy,held))

    def test_gradient_triggers(self):
        def run(r=.2,c=-.25,n=23,sat=True):
            return gradient_review([r]*32,[c]*16,[.20]*n+[1]*(32-n),positive_bt=True,finite=True,sat_pairs=2,sat_has_gradient=sat)
        self.assertFalse(any(run().values()));self.assertTrue(run(.19)['strong_cancellation']);self.assertTrue(run(c=-.26)['negative_supervised_cosine'])
        self.assertTrue(run(n=24)['clip_dominates']);self.assertTrue(run(sat=False)['saturated_signal_zero'])

    def test_cold_restore(self):
        with tempfile.TemporaryDirectory(dir=HOME/'checks') as tmp:
            par=torch.nn.Parameter(torch.tensor([1.,-2.]))
            opt=torch.optim.AdamW([par],lr=5e-5);opt.state[par].update(step=torch.tensor(64.),exp_avg=torch.ones(2),exp_avg_sq=torch.ones(2)*3)
            rng=torch.Generator().manual_seed(79);torch.manual_seed(22);random.seed(32);np.random.seed(44)
            lineage={k:fingerprint(k) for k in ('protocol','initial_adapter','schedule','greedy_replay','active_masks','kl_anchors')};cursors={'open_kl':32,'dialogue':32}
            p,h=commit(tmp,64,{'v':par},opt,rng,lineage,cursors)
            expected=[torch.rand(3).tolist(),torch.rand(3,generator=rng).tolist(),random.random(),float(np.random.rand())]
            code="""from core import *; from checkpoint import restore; import random
p,h,lin,cur=sys.argv[1:];w=torch.nn.Parameter(torch.zeros(2));o=torch.optim.AdamW([w],lr=.1);g=torch.Generator()
i=restore(Path(p),h,json.loads(lin),json.loads(cur),{'v':w},o,g);assert i==65 and w.tolist()==[1.,-2.] and o.state[w]['exp_avg_sq'].tolist()==[3.,3.] and o.param_groups[0]['lr']==5e-5
print(json.dumps([torch.rand(3).tolist(),torch.rand(3,generator=g).tolist(),random.random(),float(np.random.rand())]))"""
            out=subprocess.check_output([sys.executable,'-B','-c',code,str(p),h,json.dumps(lineage),json.dumps(cursors)],cwd=HOME/'src',text=True)
            self.assertEqual(json.loads(out),expected)
            with self.assertRaises(ValueError):restore(p,h,{**lineage,'schedule':'corrupt'},cursors,{'v':par},opt,rng)
            (p/'state.pt').write_bytes(b'damaged')
            with self.assertRaises(ValueError):restore(p,h,lineage,cursors,{'v':par},opt,rng)

    def test_kernel_isolation(self):
        with tempfile.TemporaryDirectory(dir=HOME/'checks') as tmp:
            d=Path(tmp);a=d/'allowed';b=d/'private';a.mkdir();b.mkdir();(a/'safe').write_text('safe');(b/'canary').write_text('private')
            src="""from isolation import confine;from pathlib import Path;import sys,socket
d=Path(sys.argv[1]);abi=confine([d/'allowed'],[d/'private/canary']);assert (d/'allowed/safe').read_text()=='safe'
try: socket.socket().connect(('127.0.0.1',1))
except PermissionError: pass
else: raise AssertionError('network')
print(abi)"""
            abi=subprocess.check_output([sys.executable,'-B','-c',src,str(d)],cwd=HOME/'src',text=True)
            self.assertGreaterEqual(int(abi),1)

if __name__=='__main__':
    assert os.environ.get('CUDA_VISIBLE_DEVICES')=='' and not torch.cuda.is_initialized()
    torch.set_num_threads(1)
    res=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    assert not torch.cuda.is_initialized()
    save('checks/static.json',dict(passed=res.wasSuccessful(),tests=res.testsRun,failures=len(res.failures),errors=len(res.errors),protocol_sha256=sha(HOME/'protocol-draft.json'),
        cpu_only=True,live_gpu_witness=False,training_cache_generated=0,optimizer_updates=0,external_api=0))
    sys.exit(0 if res.wasSuccessful() else 1)
