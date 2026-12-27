"""Result-blind fences against original indexed history, old blind set and prospective held tuples."""
import math
import re
from collections import defaultdict
from types import FunctionType
from rules import OLD,read,save,sha
from data_audit import legacy
import panel
from study import ident

from rule_families import operands

def rendered(s):
    return sorted({t for r in s["rows"] for t in (r["question"],*r["slots"])})

class NearIndex:
    def __init__(self, sources):
        seq={legacy.norm(t) for s in sources for t in rendered(s)}
        self.grams=[legacy.old.shingles(t.split()) for t in sorted(seq)]
        freq=defaultdict(int)
        for g in self.grams:
            for v in g:freq[v]+=1
        self.inv=defaultdict(list)
        for i,g in enumerate(self.grams):
            for v in sorted(g,key=lambda v:(freq[v],v))[:len(g)-math.ceil(.75*len(g))+1]:
                self.inv[v].append(i)

    def close(self,src):
        for t in rendered(src):
            g=legacy.old.shingles(legacy.norm(t).split())
            for i in {k for v in g for k in self.inv.get(v,())}:
                h=self.grams[i]
                if 4*len(g&h)>=3*len(g|h):return True
        return False

def overlaps(left,right):
    """All exact and >=3/4 word-4gram pairs; prefix-index only prunes provable nonmatches."""
    ref=set(legacy.norm(t) for s in right for t in rendered(s))
    grams=[legacy.old.shingles(t.split()) for t in sorted(ref)]
    freq=defaultdict(int)
    for g in grams:
        for term in g:freq[term]+=1
    index=defaultdict(list)
    for i,g in enumerate(grams):
        for term in sorted(g,key=lambda v:(freq[v],v))[:len(g)-math.ceil(.75*len(g))+1]:
            index[term].append(i)
    exact=near=0
    for txt in {legacy.norm(t) for s in left for t in rendered(s)}:
        exact+=txt in ref
        g=legacy.old.shingles(txt.split())
        for k in {i for term in g for i in index.get(term,())}:
            g2=grams[k]
            if 4*len(g&g2)>=3*len(g|g2):near+=1
    return dict(exact=exact,jaccard_075=near)

def held_generator():
    # Same archived rendering/label contract, new seed in sampling AND identity.
    state=dict(panel.produce.__globals__)
    state["ident"]=lambda *x:ident("VerifyCal/20261207/held",*x)
    return FunctionType(panel.produce.__code__,state)

def held_candidates():
    generate=held_generator()
    for fam in panel.HELD:
        for i in range(32):
            yield [s for attempt in range(96) if (s:=generate("held",fam,i,attempt)) is not None]

def audit(panel_train):
    oldheld=read(OLD/"private/held-truth.json")
    offered=set().union(*(operands(s) for s in panel_train))
    # Input-only selection never looks at model outputs. All eligible held alternatives go
    # through the historical operand fence, and exact collisions across source IDs are refused.
    for choices in held_candidates():
        for s in choices:offered.update(operands(s))
    denied,evidence=legacy.hist_numbers(offered)
    used=set().union(*(operands(s) for s in panel_train+oldheld))
    contexts={s["context"] for s in panel_train+oldheld}
    exact={legacy.norm(t) for s in panel_train+oldheld for t in rendered(s)}
    avoided=NearIndex(panel_train)
    accepted=[]
    for choices in held_candidates():
        for s in choices:
            keys=operands(s)
            ts={legacy.norm(t) for t in rendered(s)}
            if len(ts)!=4 or keys&(denied|used) or s["context"] in contexts or ts&exact or avoided.close(s):continue
            accepted.append(s);used.update(keys);contexts.add(s["context"]);exact.update(ts)
            break
        else:raise ValueError(f"new held result-blind supply exhausted {choices[0]['family']}/{choices[0]['index']}")
    train_operands={k for s in panel_train for k in operands(s)}
    assert not train_operands&denied,"historical focal numeric pair"
    assert not train_operands&set().union(*(operands(s) for s in oldheld))
    # Full historical original word-shingle, normalized-text, archived SHA and cross-partition check.
    legacy.verify_texts(panel_train+accepted)
    from second import judge
    from collections import Counter
    cells=Counter();validations=0
    for item in accepted:
        a0,a1=item['rows']
        assert a0['slots']==a1['slots'] and a0['slot']!=a1['slot'] and a0['value']!=a1['value']
        cells[item['family'],item['style']]+=1
        for row in item['rows']:
            flags=[judge(row['question'],t) for t in row['slots']]
            assert [g for g,v,kind in flags]==[j==row['slot'] for j in (0,1)]
            assert all(kind==item['style'] for _,_,kind in flags) and flags[row['slot']][1]==row['value']
            validations+=len(flags)
    assert validations==768 and len(cells)==24 and set(cells.values())=={8}
    a=overlaps(panel_train,oldheld);b=overlaps(panel_train,accepted)
    if any(a.values()) or any(b.values()):raise ValueError("training vs evaluation contamination")
    # Exposed held items and new held items deliberately share templates and families.
    # Report near reuse even when exact questions, operands and responses are unique.
    reuse=overlaps(accepted,oldheld)
    evidence.update(train_vs_old_blind=a,train_vs_new_blind=b,new_held_vs_old_held=reuse,
                    train_vs_history_exact_and_near=0,train_vs_history_operand=0,
                    new_held_sources=len(accepted),new_held_independently_validated=validations,new_held_cells={f+"/"+s:n for (f,s),n in cells.items()},historical_files=len(evidence["input_sha256"]),
                    note="Structural similarities between two iterations of the same held generator are disclosed separately. The new and old held packets use the same six evaluation schemas and four frozen styles. New held question/candidate exact hashes and operand tuples must be fresh; displayed template near-overlap between those two held packets is reported rather than scoring a different rendering as the archived generator. No endpoint run.")
    save("data/new-held-sources.json",accepted)
    save("checks/data-fence.json",evidence)
    return accepted
