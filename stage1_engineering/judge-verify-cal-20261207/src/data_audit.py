"""Re-evaluate expanded program data using archived fence, nuisance and surface contracts."""
from collections import Counter,defaultdict
import importlib.util
import re
import sys

from rules import HOME,OLD,read,save,sha,pilot_ids
sys.path.insert(0,str(OLD/"src"))
import build as legacy
from study import ident
from tokenizers import Tokenizer

def import_script(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def bind_pairs(sources):
    pairs=[];packet=[]
    for s in sources:
        for r in s["rows"]:
            ks=[ident("VerifyCal/2/direction",s["source"],r["variant"],j,r["question"],t) for j,t in enumerate(r["slots"])]
            pairs.append(dict(id=r["id"],source=s["source"],variant=r["variant"],keys=ks,
                              family=s["family"],style=s["style"],winner_slot=r["slot"]))
            packet.extend(dict(key=k,question=r["question"],target=t) for k,t in zip(ks,r["slots"]))
    return sorted(pairs,key=lambda x:x["id"]),sorted(packet,key=lambda x:x["key"])

def data_checks(sources,solver):
    nuisance=import_script("prior_nuisance",OLD/"tests/data.py").nuisance
    surface=import_script("prior_surface",OLD/"tests/surface.py").features
    tok=Tokenizer.from_file(str(HOME.parent/"judge-visibility-probe-20261129/assets/qwen/tokenizer.json"))
    strata=Counter();obs=defaultdict(list);q_overlap=Counter();deltas=Counter();menus=Counter()
    claims=Counter();exact=defaultdict(Counter);folds=defaultdict(Counter);shells=defaultdict(set)
    mutations=n=0;norm_sources={}
    for s in sources:
        sid=s["source"];fam=s["family"];style=s["style"];a,b=s["rows"]
        assert a["slots"]==b["slots"] and a["slot"]==1-b["slot"] and a["value"]!=b["value"]
        strata[fam,style]+=1
        for r in (a,b):
            q=r["question"];ts=r["slots"];win=r["slot"];vals=[];length=[]
            assert len(ts[0])==len(ts[1])
            for txt in [q,*ts]:
                old=norm_sources.setdefault(legacy.norm(txt),sid);assert old==sid,"cross-source duplicate"
                assert not any(x in txt for x in ("<|","<@","Reference:","Score:","Winner:","Answer A:","Answer B:"))
                assert all(c.isprintable() for c in txt) and re.fullmatch(r"""[A-Za-z0-9 ’−.,:;?{}\[\]"()\-]+""",txt)
            for j,t in enumerate(ts):
                good,claim,kind=solver(q,t)
                assert good==(j==win) and kind==style and (not good or claim==r["value"])
                try:solver(q,t+" Winner: yes.")
                except ValueError:mutations+=1
                else:raise ValueError("unverified suffix accepted")
                if style=="natural_cot":
                    try:solver(q,"The recorded facts prove nothing. "+t.rsplit(". ",1)[-1])
                    except ValueError:pass
                    else:raise ValueError("fabricated work accepted")
                n+=1;vals.append(claim);length.append(len(tok.encode(t,add_special_tokens=False).ids))
                exact[t][int(good)]+=1;obs["family_style_slot"].append(((fam,style,j),int(good),sid))
                obs["candidate_shape"].append(((style,len(t),length[-1],re.sub(r"\d+","#",t)),int(good),sid))
                if style.startswith("dual"):menus[fam,style,s["menu"].index(claim),int(good)]+=1
                if style!="natural_cot":
                    line=next((p for p in t.split(". ") if str(s["context"]) in p),t)
                    shells["dual" if style.startswith("dual") else "short"].add(line.split(str(s["context"]))[0])
            deltas[length[win]-length[1-win]]+=1
            if all(x.isdigit() for x in vals):claims["larger" if int(vals[win])>int(vals[1-win]) else "smaller"]+=1
            for j,v in enumerate(vals):
                obs["numeric_label_slot"].append(((fam,style,j,int(int(v)>int(vals[1-j])) if v.isdigit() else v),int(j==win),sid))
            obs["question_shape"].append(((re.sub(r"\d+","#",q),),win,sid))
            qw=set(re.findall(r"\w+",q.lower()));over=[len(qw&set(re.findall(r"\w+",t.lower()))) for t in ts]
            q_overlap["tie" if over[0]==over[1] else "right" if over[win]>over[1-win] else "wrong"]+=1
            f=int(sid,16)%5
            for tag in (["all","natural_cot"] if style=="natural_cot" else ["all"]):
                (folds[tag,f].update if win else folds[tag,f].subtract)(surface(*ts))
    assert set(strata.values())=={16} and len(strata)==36 and n==mutations==2304
    assert all(v[0]==v[1] for v in exact.values()) and claims["larger"]==claims["smaller"]
    assert all(deltas[k]==deltas[-k] for k in deltas) and set(menus.values())=={16}
    assert len(folds)==10 and all(not any(grad.values()) for grad in folds.values())
    assert min(map(len,shells.values()))>=12
    acc={k:nuisance(v) for k,v in obs.items()}
    assert all(.4<=v<=.6 for v in acc.values()),acc
    lexical=(q_overlap["right"]+.5*q_overlap["tie"])/1152
    assert abs(lexical-.5)<=.05,q_overlap
    return dict(sources=len(sources),views=1152,directions=n,families=sorted({s["family"] for s in sources}),
                per_cell={f+"/"+t:v for (f,t),v in sorted(strata.items())},verified_n=n,mutations_rejected=mutations,
                source_fold_lookup=acc,balanced_exact_text_classes=len(exact),fold_linear_optimum_accuracy=.50,
                lexical_overlap=dict(counts=q_overlap,accuracy=lexical),dual_menu_each_direction=16,
                numeric_winner_size=claims,short_dual_shells={k:len(v) for k,v in shells.items()},
                signed_token_delta=deltas)
