"""CPU fixtures, existing asset/schedule cross-checks and reproducible review receipt."""
import hashlib
import json
import math
import unittest
from collections import Counter
from fractions import Fraction
from itertools import product

import numpy as np
from scipy.stats import binomtest
from rules import *
from power import bootstrap_tail, absolute_weights, relative_chance

class ContractTest(unittest.TestCase):
    def test_native_parser(self):
        vocab={80:"work",81:" Score:",82:"\nScore:",83:" ",84:"Score: text",85:"score:",151645:""}
        dec=lambda ids:"".join(str(t-15) if t in DIGITS else vocab[t] for t in ids)
        for ids,want in [([82,83,20,151645],[2]),([80,81,15],[2]),([81,20,82,16],[1,3]),
                         ([84,15,151645],[]),([85,15],[]),([80]*189+[81,83,20],[191]),([80]*192,[])]:
            self.assertEqual(marks(ids,dec),want)
        self.assertEqual(marks([15,20],dec),[])  # no marker from original prompt

    def test_readout_and_derivative(self):
        row=np.linspace(-4,2,64); row[20]=12
        u,z=utility(row,3);u1,z1=utility(row,1)
        self.assertTrue(u<u1 and z==z1)
        x=row[15:21]/3;p=np.exp(x-x.max());p/=p.sum()
        for j in range(6):
            h=np.zeros_like(row);h[15+j]=1e-5
            self.assertAlmostEqual((utility(row+h,3)[0]-utility(row-h,3)[0])/2e-5,
                                   p[j]*(j-u)/3,places=8)
        self.assertAlmostEqual(utility(np.ones(64),3)[0],2.5)
        self.assertRaises(ValueError,utility,[float("nan")]*24,3)

    def test_text_filter_contract(self):
        checks=read(HOME/"checks/filter-fixtures.json")
        self.assertEqual(checks["status"],"PASS")
        self.assertGreaterEqual(checks["cases"],12)

    def test_schedule_and_loss_mass(self):
        blocks=read(OLD/"private/blocks.json");pairs=read(HOME/"data/train-pairs.json")
        selected={k for p in pairs for k in p["keys"] if int(k[:2],16)%2==0}
        retained={p["id"] for i,p in enumerate(pairs) if i%4}
        rows=list(schedule(blocks,pairs,selected,retained))
        expected=[(2*j+1)*1277//(2*576) for j in range(576)]
        self.assertEqual([i for i,r in enumerate(rows) if r["views"]],expected)
        self.assertEqual(sorted(i for r in rows for i in r["program"]),sorted(retained))
        origins={p["id"]:p["source"] for p in pairs}
        for r in rows:
            self.assertTrue(not r["views"] or len(r["views"])==2 and all(origins[i]==r["source"] for i in r["views"]))
        self.assertEqual(sorted(k for r in rows for k in r["ce"]),sorted(selected))
        human=[h for r in rows for h in r["human"]]
        self.assertEqual([h["position"] for h in human],list(range(5108)))
        self.assertEqual({h["row"] for h in human if not h["safety_mask"]},{2045,7637,8237})
        counts=dict(human=len(rows),program=len(retained),ce=len(selected),**Counter(r["kl"] for r in rows))
        self.assertEqual((counts["dialogue"],counts["open_kl"]),(639,638))
        coeff=coefficients(counts)
        self.assertEqual({k:coeff[k]*n/1277 for k,n in counts.items()},MASS)
        self.assertEqual(list(MASS.values()),list(map(Fraction,[".45",".15",".20",".12",".08"])))
        self.assertRaises(ValueError,coefficients,{**counts,"program":0})
        for step in (0,64,640,1277):
            states={k:k for k in ("adapter","optimizer","cpu_rng","device_rng","kl_cursors")}
            payload=snapshot(step,"order","bank",states);h=hashlib.sha256(payload).hexdigest()
            nxt=restore(payload,h,"order","bank",states)
            self.assertEqual(rows[:step]+rows[nxt-1:],rows)
            self.assertRaises(ValueError,restore,payload,h,"order","bad",states)

    def test_native_state_byte_roundtrip(self):
        # In-memory synthetic resource bytes. No model initialization or optimizer step.
        from safetensors.numpy import save as pack, load as unpack
        slots={"adapter":np.array([[.25,-.5]],dtype="<f4"),
               "optimizer":np.array([[.125,.375],[1.,2.]],dtype="<f4"),
               "cpu_rng":np.array([11,25,219],dtype="u1"),
               "device_rng":np.array([67,24,33],dtype="u1"),
               "kl_cursors":np.array([12,11],dtype="<i8")}
        def hashes(state):
            return {k:hashlib.sha256(v.dtype.str.encode()+str(v.shape).encode()+v.tobytes()).hexdigest()
                    for k,v in state.items()}
        native=pack(slots)
        seals=hashes(slots)
        commit=snapshot(64,"layout-fixture","bank-fixture",seals)
        restored=unpack(native);digest=hashlib.sha256(commit).hexdigest()
        for k,arr in restored.items():
            self.assertEqual(arr.tobytes(),slots[k].tobytes())
        self.assertEqual(restore(commit,digest,"layout-fixture","bank-fixture",hashes(restored)),65)
        damaged=dict(restored);damaged["kl_cursors"]=np.array([11,12],dtype="<i8")
        self.assertRaises(ValueError,restore,commit,digest,"layout-fixture","bank-fixture",hashes(damaged))

    def test_coverage_batch_boundaries(self):
        rows=[dict(**p,true_ok=True,false_ok=True) for p in read(HOME/"data/train-pairs.json")]
        self.assertTrue(coverage_gate(rows))
        self.assertFalse(coverage_gate([dict(r,false_ok=False) for r in rows]))
        self.assertFalse(coverage_gate([dict(r,true_ok=False,false_ok=False) if r["style"]=="short" else r for r in rows]))
        self.assertFalse(coverage_gate([dict(r,true_ok=False,false_ok=False) if r["family"]=="both" else r for r in rows]))
        self.assertRaises(ValueError,coverage_gate,rows[:-1])
        self.assertEqual(select_batch({2:256,4:253,8:254}),8)
        self.assertEqual(select_batch({2:255,4:254,8:253}),4)
        self.assertEqual(select_batch({2:253,4:250,8:None}),1)
        self.assertRaises(ValueError,select_batch,{2:255,4:254})
        good={(i,0):[(2,2),(2,2)] for i in range(36)}
        self.assertFalse(pilot_upper(good)["futile"])
        self.assertTrue(pilot_upper({k:[(2,0),(2,0)] for k in good})["futile"])

    def test_deterministic_filter_and_manifest_join(self):
        from selection import seed,blind_review_ids,adjudicate
        from trace_checks import grounded,own,semantic,equations
        training=read(HOME/'data/train-sources.json')
        for s in training:
            fam=s['family']
            if fam not in ('band','unless_mutex','consensus'):continue
            for r in s['rows']:
                q=r['question']
                self.assertFalse(grounded(fam,q,'The conclusion is nice.'))
                if fam=='consensus':body='The intake and outlet are in the same state.'
                else:
                    import re
                    actual=re.search(r'Reading: (\d+)',q)[1]
                    body=f"The reading is {actual} and the lower threshold is {s['context']}; check the pump."
                self.assertTrue(grounded(fam,q,body))
        self.assertFalse(own('The target incorrectly states that ',len('The target incorrectly states that ')))
        self.assertTrue(own('The sample is not equal, so ',len('The sample is not equal, so ')))
        self.assertFalse(equations("3 * 300 = 901"))
        self.assertTrue(equations("893 / 6 = 148.83"))
        pairs=read(HOME/'data/train-pairs.json')
        one=training[0];part=[p for p in pairs if p['source']==one['source']]
        draws=[dict(key=k,draw=j,seed=seed(k,j),output_ids=[],stop="CAP",receipt_sha="fixture")
               for p in part for k in p['keys'] for j in range(8)]
        selected,_,why,rows=adjudicate([one],part,draws,lambda x:"")
        self.assertEqual((len(selected),sum(why.values()),len(rows)),(0,32,2))
        self.assertRaises(ValueError,adjudicate,[one],part,draws[:-1],lambda x:"")
        self.assertRaises(ValueError,adjudicate,[one],part,draws+[draws[0]],lambda x:"")
        fake={str(i):dict(style=i%4,positive=bool(i%2)) for i in range(40)}
        self.assertEqual(blind_review_ids(fake),blind_review_ids(dict(reversed(list(fake.items())))))
        self.assertEqual(len(blind_review_ids(fake)),32)

    def test_gate_boundaries(self):
        a=[168,84,84,42]
        self.assertTrue(closed(a,65,43,True))  # p<=.05; no multiplicity adjustment
        self.assertGreater(mcnemar(106,84),Fraction(1,20))
        self.assertFalse(closed(a,106,84,True))
        self.assertFalse(closed(a,21,0,True))
        for i in range(4):
            v=a[:];v[i]-=1;self.assertFalse(closed(v,22,0,True))
        self.assertTrue(instrument([1.0]*730+[None]*38,768,730))
        self.assertFalse(instrument([1.0]*729+[None]*39,768,730))
        self.assertFalse(instrument([.499]+[1.]*111,112,107))
        p=[4,65,49,146,232,.001,-.079,True]
        self.assertTrue(public_gate(*p))
        for i,bad in enumerate([3,64,48,145,231,0,-.08,False]):
            q=p[:];q[i]=bad;self.assertFalse(public_gate(*q))
        valid=[6]*5+[7]*11
        self.assertTrue(pool_gate(valid,12,8,True))
        self.assertFalse(pool_gate(valid,12,7,True))
        slots=[dict(nonblank=True,chars=n,strip_sha=k) for k,n in enumerate([2501,2500,4,4,4,4,4])]
        self.assertEqual(pool_group(slots,[.3,.3,0,0,0,0,0])["pair"],[1,2])
        self.assertTrue(pool_group(slots,[.3,.3,0,0,0,0,0])["wide"])
        self.assertFalse(pool_group(slots,[.29,.29,0,0,0,0,0])["wide"])
        self.assertTrue(pool_group(slots,[.1,.1,0,0,0,0,0])["wide_010"])
        for result in ("FAIL","MODEL_INSTRUMENT_FAIL","INCOMPLETE","PASS"):
            self.assertEqual(evaluation_route({"CLOSED":result}),"MEASURE_REMAINING")
        self.assertEqual(evaluation_route(dict(CLOSED="FAIL",PUBLIC="PASS",POOL="PASS")),"STOP_SCIENTIFIC")
        self.assertEqual(evaluation_route(dict(CLOSED="FAIL",PUBLIC="MODEL_INSTRUMENT_FAIL",POOL="PASS")),"STOP_TERMINAL_MODEL_FAILURE")
        self.assertTrue(evaluation_route(dict(CLOSED="PASS",PUBLIC="PASS",POOL="PASS")).startswith("REVIEW"))

    def test_analytic_power(self):
        # Compare bootstrap CDF to brute enumeration for a miniature trinomial problem.
        units=[-1,0,0,1,1];tail=sum(sum(x)/5<=-.1 for x in product(units,repeat=5))/5**5
        self.assertAlmostEqual(bootstrap_tail(5,3,2,.1),tail)
        self.assertAlmostEqual(float(mcnemar(25,12)),binomtest(25,37,alternative="greater").pvalue)
        w=absolute_weights()
        for e in range(7):self.assertAlmostEqual(w[e]/math.comb(192,e),1)
        self.assertTrue(relative_chance(192,(0,0))==1 and relative_chance(192,(1,1))==0)
        self.assertEqual(read(HOME/"checks/power.json")["public"]["cal_margin"],.08)

    def test_bindings_and_checks(self):
        cfg=read(HOME/"protocol-draft.json")
        for path,h in cfg["input_pins"].items():self.assertEqual(sha(ROOT/path),h)
        open_anchors=read(HOME/"checks/open-kl-anchors.json")
        self.assertEqual(len({r["row"] for r in open_anchors["rows"]}),48)
        pool=read(HOME/"checks/pool-readout.json")
        self.assertEqual((pool["totals"]["1"]["legal"],pool["totals"]["1"]["wide_030"]),(7,0))
        self.assertEqual(len(pool["directions"]),112)
        controls=read(HOME/"checks/public-control-scales.json")["results"]
        self.assertEqual([controls[k]["correct"]["3"] for k in ("raw","cal")],[203,225])
        self.assertEqual(cfg["fit"]["masses"],{k:str(v) for k,v in MASS.items()})
        self.assertEqual(cfg["gates"]["public"]["relative"]["Cal_lower_exclusive"],-.08)
        self.assertEqual(sha(OLD/"protocol-draft.json"),"e60adf139debddb35ff93416b37421ee0320fe5654a419d30b4b7e10f5612eb2")

if __name__=="__main__":
    import os,sys,platform,scipy
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ContractTest)
    names=[case.id() for case in suite]
    res=unittest.TextTestRunner(verbosity=2).run(suite)
    out=dict(status="PASS" if res.wasSuccessful() else "FAIL",cases=names,ran=res.testsRun,
             errors=[x[1] for x in res.errors+res.failures],python=platform.python_version(),
             numpy=np.__version__,scipy=scipy.__version__,cuda_visible_devices=os.environ.get("CUDA_VISIBLE_DEVICES"),
             model_generation=0,training=0,API=0,dynamic_checks="UNMEASURED",
             protocol_sha=sha(HOME/"protocol-draft.json"),
             artifacts={str(p.relative_to(HOME)):sha(p) for p in [*sorted((HOME/"src").glob("*.py")),
                   HOME/"src/check.sh",*[HOME/"checks"/n for n in ("power.json","cost.json","pool-readout.json","filter-fixtures.json","saturation-denominators.json","public-control-scales.json")]]})
    save("checks/static.json",out)
    sys.exit(0 if res.wasSuccessful() else 1)
