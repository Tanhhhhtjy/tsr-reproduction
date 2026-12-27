from pathlib import Path
import sys
K=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(K.parent/'src'))
from common import *
p=read(F/'protocol.json')
spec=dict(primary=PIN,motivation='Adaptive diagnostic specified after reading the original Qwen primary panel and legacy anchor. The original data motivated this analysis; same sources and weights, no new generalization test.',
 question='At the last space in the naturally emitted Score: prefix, does replacing only all-layer cached K/V vectors for the original glyph move the score, or does transmission primarily use contextualized vectors stored at other positions? Is the pattern consistent across the original and calibrated models?',
 design='17 sources: legacy anchor plus preassigned primary expression and both targets (true and fixed foil) per 16-source panel. Same complete native closed D input, including physical masks and positions. U+2212 vs ASCII without other differences. Build unmodified U and ASCII K/V histories up to and including native Score colon; feed the same terminal space as last step. Cross origin of cached glyph entry (U,A) by origin of all remaining entries (U,A) at all layers. Measure the full vocabulary. UU and AA must separately equal archived native full first-score arrays bit for bit and all four interventions read identical native score prefixes. Left of glyph causal histories are common; quantify any numerical disagreement. Mixed caches are an intervention at the boundary before one forward, with no claim that the states are on the natural manifold. The final query and new K/V at the space are re-computed in every condition.',
 estimands='U(c) is normalized 0–5 score. For each condition rank margin = U(true)-U(foil); total=AA-UU; glyph contribution=(AU-UU+AA-UA)/2; other=(UA-UU+AA-AU)/2; interaction=AA-AU-UA+UU. First letter is source of glyph K/V, second of other K/V. Report anchor separately, complete signed source contrasts and their means on 16 sources. Equal split of interaction is a descriptive convention; provide both raw conditional effects, no proportions when total near zero. Distinguishes last-read direct address vs already contextualized history only; not attention maps, semantic misparse or an internal arithmetic algorithm. No new significance or promotion gate.',
 failure='Do not interpret a source/model when either native prefix or either complete clean tensor fails a bitwise witness or altered cache causes nonfinite output. Never pick favorable rows. No adaptive changes to design. Technical repairs must preserve the checks.',
 inputs={},resource='same single A800 serial coordinator and 14400s pooled hard cap; CPU verification offline.')
for m in ('base','Cal'):
    rr=load_inputs(m);rows={r['key']:r for r in rr};out=[]
    for s in [None]+p['panel']:
        if s is None:sid='anchor';c=4;w=6;templ='anchor_{g}_D{t}'
        else:
            sid=s['id'];c=s['c'];w=c+s['target_b']*s['d'];b=c+s['primary_b']*s['d'];templ=sid+'_'+str(b)+'_{g}_D{t}'
        for target in (c,w):
            keys=[templ.format(g=g,t=target) for g in ('U','A')]
            xx,yy=[rows[k]['xyz'] for k in keys]
            diff=[i for i,(a,b) in enumerate(zip(xx[0],yy[0],strict=True)) if a!=b]
            assert xx[1:]==yy[1:] and len(diff)==1 and (xx[0][diff[0]],yy[0][diff[0]])==(33263,12) and xx[1][diff[0]]==1
            out.append(dict(sid=sid,key=sid+'_'+str(target),true=target==c,target=target,keys=keys,xy=[xx,yy],index=diff[0],ext=[10570,25,220]))
    out_path=K/'inputs'/(m+'.json');put(out_path,out);spec['inputs'][m]=sha(out_path)
spec_path=K/'protocol.json'
if spec_path.exists():assert read(spec_path)==spec
else:put(spec_path,spec)
print(sha(spec_path))
