"""CPU replay of existing pool score rows, plus input-only CE eligibility bounds."""
from collections import Counter
import numpy as np
from safetensors import safe_open
from tokenizers import Tokenizer
from rules import PUBLIC,OLD,HOME,read,sha,save,present,marks,pool_group,utility

def pool():
    prior=read(PUBLIC/"verification.json")
    manifest=read(PUBLIC/"raw-hashes.json")
    refs=read(PUBLIC/"readouts.json")
    assert prior["raw_manifest"]==sha(PUBLIC/"raw-hashes.json") and prior["readouts"]==sha(PUBLIC/"readouts.json")
    tok_file=HOME.parent/"judge-visibility-probe-20261129/assets/qwen/tokenizer.json"
    tok=Tokenizer.from_file(str(tok_file))
    decode=lambda ids: tok.decode(ids,skip_special_tokens=False)
    groups=read(PUBLIC/"truth.json")["pool"]
    old={g["id"]:g for g in read(PUBLIC/"per-pool.json")["probe"]}
    rows=[];directions={};errs=[]
    for group in groups:
        scores={1:[],3:[]}
        for i,s in enumerate(group["slots"]):
            key=s["key"]
            assert i==s["slot"] and key not in directions
            rc=PUBLIC/"raw"/key/"receipt.json";raw=rc.with_name("logits.safetensors")
            r=read(rc)
            assert sha(rc)==manifest[key]["receipt"] and sha(raw)==manifest[key]["logits"]==r["raw_sha256"]
            ids=r["output_ids"];hits=marks(ids,decode)
            assert r["key"]==key and r["group"]=="pool" and hits==refs[key]["hits"] and len(hits)==1
            at=hits[0]
            with safe_open(raw,framework="pt",device="cpu") as f:
                srow=f.get_slice("logits")
                assert srow.get_shape()==[len(ids),152064]
                row=srow[at:at+1].float().numpy()[0]
            one,z=utility(row,1);three,z3=utility(row,3)
            # Independent identity from the legacy conditional digit probabilities.
            p=np.power(np.asarray(refs[key]["probabilities"]),1/3)
            errs.append(max(abs(three-p@np.arange(6)/p.sum()),abs(refs[key]["u"]-one),abs(z-refs[key]["Z"])))
            assert row.argmax()==ids[at] and z==z3
            directions[key]=dict(mark=at,digit=ids[at]-15,Z=z,u1=one,u3=three)
            scores[1].append(one);scores[3].append(three)
        g={str(t):pool_group(group["slots"],scores[t]) for t in (1,3)}
        assert g["1"]["pair"]==old[group["id"]]["pair"] and g["1"]["wide_010"]==old[group["id"]]["wide"]
        rows.append(dict(id=group["id"],by_tau=g))
    assert len(rows)==16 and len(directions)==112 and max(errs)<1e-12
    totals={str(t):dict(legal=sum(r["by_tau"][str(t)]["pair"] is not None for r in rows),
                        wide_030=sum(r["by_tau"][str(t)]["wide"] for r in rows),
                        wide_010=sum(r["by_tau"][str(t)]["wide_010"] for r in rows),
                        any_overcap_at_max=sum(r["by_tau"][str(t)]["overcap"] for r in rows)) for t in (1,3)}
    save("checks/pool-readout.json",dict(inputs={p:sha(PUBLIC/p) for p in
        ("verification.json","raw-hashes.json","readouts.json","truth.json","per-pool.json")},
        tokenizer_sha=sha(tok_file),checked_receipts_and_logit_files=112,max_abs_independent_error=max(errs),
        totals=totals,groups=rows,directions=directions,pair_changed=sum(
            r["by_tau"]["1"]["pair"]!=r["by_tau"]["3"]["pair"] for r in rows),
        interpretation="Same frozen raw sequences, different utility map and sometimes different extrema. Wide uses legal AND span >= .30 (also report .10); scale-only movement does not establish training gain or correctness."))

def saturation():
    tau_file=PUBLIC.parents[2]/"analysis/judge-verify-then-score-20261206/tau-utilities.json"
    utilities=read(tau_file)
    by_group={}
    for group,keys in (("public",[k for r in read(PUBLIC/"truth.json")["public"] for k in r["keys"]]),
                       ("pool",[s["key"] for g in read(PUBLIC/"truth.json")["pool"] for s in g["slots"]])):
        values=[utilities["public|"+k] for k in keys if "public|"+k in utilities]
        by_group[group]=dict(total=len(keys),valid=len(values),tau1=sum(v[0]>=4.99 for v in values),
                             tau3=sum(v[2]>=4.99 for v in values))
    save("checks/saturation-denominators.json",dict(input_sha256=sha(tau_file),
         cutoff="u >= 4.99",by_group=by_group,combined={k:sum(g[k] for g in by_group.values()) for k in ("total","valid","tau1","tau3")}))

def public_controls():
    # Keep original D interface and native score coordinates. Only change the temperature.
    manifest={}
    results={}
    for model in ("raw","cal"):
        counts={1:0,3:0};flips=[];good={}
        for row in read(PUBLIC/"truth.json")["public"]:
            us={1:[],3:[]}
            for i,k in enumerate(row["keys"]):
                root=HOME.parent
                if model=="raw":
                    folder=root/"judge-qwen-self-20261130/amended/raw/Qwen/unique"/row["id"]/("D"+str(i))
                else:
                    folder=root/"judge-qwen-cal-20261130/formal/raw/public/unique"/k
                r=read(folder/"receipt.json")
                digest=sha(folder/"logits.safetensors")
                assert digest==r.get("raw_sha256",r.get("logits_sha256"))
                manifest[model+"/"+k]=[sha(folder/"receipt.json"),digest]
                if model=="raw":
                    marks_=r["score_positions"]; ix=marks_[0]["position"] if marks_ else None
                else:
                    ix=r["mark"]["index"] if r["mark"] else None
                if ix is None:
                    for v in us.values():v.append(None)
                    continue
                with safe_open(folder/"logits.safetensors",framework="pt",device="cpu") as f:
                    data=f.get_tensor("score_"+str(ix)).float().numpy()
                for tau in us:us[tau].append(utility(data,tau)[0])
            flags=[None not in s and s[row["winner"]]>s[1-row["winner"]] for s in us.values()]
            assert flags[0]==row[model+"_ok"]
            for tau,flag in zip(us,flags):counts[tau]+=int(flag)
            good[row["id"]]=[bool(i) for i in flags]
            if flags[0]!=flags[1]:flips.append(row["id"])
        results[model]=dict(correct=counts,changed_correctness=flips,paired_flags_tau1_tau3=good)
    save("checks/public-control-scales.json",dict(n=287,results=results,receipts=manifest))

if __name__=="__main__":
    pool()
    saturation()
    public_controls()
