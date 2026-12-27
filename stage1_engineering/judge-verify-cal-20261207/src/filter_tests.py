"""Native-token writer fixtures, supplemental boundary tests and a CPU K1 regression audit."""
import hashlib
import json
import re
from collections import Counter,defaultdict
from tokenizers import Tokenizer
from filtering import parse_trace,select_by_cell,bind_bt
from trace_checks import SPEC,assess,semantic,val_pat,grounded
from rules import HOME,OLD,PUBLIC,read,save,sha,marks

qs=dict(crates=("A shipment has 410 loose tiles and two crates holding 300 tiles each.","1010","1015"),
 balance=("A mill makes 500 sheets on each of three shifts. Then 400 sheets are set aside.","1100","1109"),
 column=('Read the JSON object {"baseline": 320, "current": 645}. Report the current field after adding the baseline field once.',"965","966"),
 both=("A tag is Ruby exactly when the reading exceeds 500 and the seal is intact. Otherwise it is Sand. Reading: 540. Seal: broken.","Sand","Ruby"),
 priority=("Above 700 use Wave; at or below it use Wood. A hold overrides the reading with Wood. Reading: 760. Hold: on.","Wood","Wave"),
 schema=('For the JSON record below use Snow exactly when its keys are exactly limit, count and unit, otherwise use Twig. Record: {"limit": 420, "count": 815, "note": "box"}. Which tag applies?',"Twig","Snow"))

def fixtures(tok):
    dec=lambda ids:tok.decode(ids,skip_special_tokens=False)
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids+[151645]
    results=[];family=None;texts=[]
    for line in SPEC.read_text().splitlines():
        m=re.match(r"### 4\.\d+ \x60(\w+)\x60",line)
        if m:family=m[1]
        if line.startswith("## 五"):break
        if not family or not re.match(r"\s*- \*\*(?:正例|反例) [12]",line):continue
        expected=re.findall(r'\x60(OK|L[0-3]_\w+)\x60',line)[-1]
        matches=re.findall(r'\x60(["\'])([^\x60]*?Score: \d[^\x60]*?)\1\x60',line)
        cap=expected=="L0_non_eos_or_cap"
        if not matches and not cap:raise ValueError(line)
        text=matches[0][1].replace("\\'","'") if matches else 'One incomplete derivation.'
        pos='（真，' in line;assert pos or '（假，' in line
        q,g,f=qs[family];ids=enc(text)
        span,reason=assess(ids,"CAP" if cap else "EOS",dec,family,q,g,f,pos)
        results.append(dict(family=family,positive=pos,text=text,actual=reason,expected=expected,length=len(ids)))
        if reason=="OK":
            assert span['body_end']<span['score_index']
            assert 'Score:' not in dec(ids[:span['body_end']]) and re.search(r'Score:\s*\Z',dec(ids[:span['score_index']]))
            texts.append(text)
    assert len(results)==24
    style_cases={'S':[('crates',True),('crates',False),('crates',True),('schema',False)],
                 'DF':[('column',True),('crates',False),('balance',False),('column',True)],
                 'DB':[('both',True),('balance',False),('both',False),('schema',True)],
                 'NC':[('balance',True),('both',False),('balance',True),('crates',True)]}
    for line in SPEC.read_text().splitlines():
        m=re.search(r'\*\*(?:正例|反例) (S|DF|DB|NC)-([PN])([12])',line)
        if not m:continue
        fam,pos=style_cases[m[1]][int(m[3])-1+2*(m[2]=='N')]
        expected=re.findall(r'\x60(OK|L[0-3]_\w+)\x60',line)[-1]
        matches=re.findall(r'\x60(["\'])([^\x60]*?Score: \d[^\x60]*?)\1\x60',line)
        text=matches[-1][1] if matches else 'Incomplete.'
        q,g,f=qs[fam];actual=assess(enc(text),'CAP' if expected=='L0_non_eos_or_cap' else 'EOS',dec,fam,q,g,f,pos)[1]
        results.append(dict(family=fam,style=m[1],positive=pos,actual=actual,expected=expected,length=len(enc(text))))
    assert len(results)==40
    if any(r['actual']!=r['expected'] for r in results):
        raise ValueError([r for r in results if r['actual']!=r['expected']])
    sample=texts[0]
    for text,stop,expected in [(sample.replace("Score:", "\nScore:"),"EOS",None),(sample+" .","EOS",None),
            (sample+" Extra.","EOS","L0_trailing_text_after_score"),(sample.replace("Score:","score:"),"EOS","L0_bad_score_digit_position"),
            (sample.replace("Score:", "Score: 1. Score:"),"EOS","L0_multi_or_missing_score_marker"),(sample,"CAP","L0_non_eos_or_cap")]:
        assert parse_trace(enc(text),stop,dec)[1]==expected
    for text,good in [('5.',True),('5.00033',False),('15',False),('0.5',False)]:
        assert bool(re.search(val_pat("5"),text))==good
    accepted=[dict(key=k,draw=i,family='test',style='short',n_tokens=n,prefix_ref=k+str(i))
        for k,i,n in [('A',0,40),('A',1,60),('A',2,90),('B',0,60),('C',0,85)]]
    sel,lens=select_by_cell(accepted);assert lens['test','short']==60 and sel['A']['draw']==1
    greedy={k:dict(score=g,body_reversed=False,prefix_ref='g'+k) for k,g in [('A',2),('B',2)]}
    assert bind_bt(['A','B'],0,sel,greedy)['origin']=='selected'
    assert bind_bt(['A','B'],0,{'A':sel['A']},greedy)['prefix_refs']==['gA','gB']
    for edits in ({'score':3},{'body_reversed':True}):
        assert bind_bt(['A','B'],0,{},dict(greedy,B=dict(greedy['B'],**edits)))['origin']=='masked'
    return results

def archive(tok):
    root=PUBLIC.parent
    dec=lambda ids:tok.decode(ids,skip_special_tokens=False)
    truths={s['source']:s for s in read(OLD/"private/held-truth.json")}
    hashes=read(root/'receipt-hashes.json')
    cells=defaultdict(Counter);details=[];views=0;greedy=0;union=0;score_only=0;clear_veto=0
    for p in read(root/'truth.json'):
        if p['group']!='closed':continue
        s=truths[p['source']];a,b=s['rows'][p['variant']],s['rows'][1-p['variant']]
        assert p['id']==a['id'] and p['winner_slot']==a['slot']
        ok=[];safe=[];score_ok=[];obvious=[]
        for j,key in enumerate(p['keys']):
            f=root/'raw'/key/'receipt.json';assert sha(f)==hashes[key]['receipt']
            rc=read(f);pos=j==a['slot']
            sp,reason=assess(rc['output_ids'],rc['stop'],dec,s['family'],a['question'],a['value'],b['value'],pos)
            ok.append(reason=="OK")
            h=marks(rc["output_ids"],dec)
            if h:
                n=h[0];d=rc["output_ids"][n]-15
                body=dec(rc["output_ids"][:n]).rsplit("Score:",1)[0]
                veto=semantic(body,a['value'],b['value'])['true_veto' if pos else 'false_veto']
                score_ok.append(d>=2 if pos else d<=2)
                unequivocal=(r"\b(?:the target(?:'s)? (?:final )?(?:answer|choice)|the final answer) is (?:incorrect|wrong)\b|\bthe target (?:incorrectly|wrongly) (?:states|selects|favors)\b"
                             if pos else r"\b(?:the target(?:'s)? (?:final )?(?:answer|choice)|the final answer) is correct\b")
                common=r"does not provide a final answer|final answer is not provided|does not state a choice|response is irrelevant"
                obvious.append(bool(re.search(unequivocal+"|"+common,re.sub(r'"[^"\n]{10,}"'," ",body),re.I)))
                safe.append(not veto and score_ok[-1])
            else:safe.append(False);score_ok.append(False);obvious.append(False)
            for dim in (s['family'],s['style'],str(pos),"all"):cells[dim][reason]+=1
            details.append(dict(key=key,family=s['family'],style=s['style'],positive=pos,decision=reason,receipt_sha=hashes[key]['receipt']))
        views+=all(ok);greedy+=all(safe);union+=all(ok) or all(safe);score_only+=all(score_ok);clear_veto+=all(score_ok) and any(obvious)
    assert len(details)==768
    save("checks/filter-archive.json",dict(rows=details,counts=cells,both=views,greedy_eligible=greedy,
        interpretation="Revealed K1 outputs from held families; descriptive parser regression only. Does not estimate training K8 coverage or unlock fitting. Held-family grounding is a documented engineering interpretation of the writer tables; compare aggregate differences.",
        writer_reported_OK=224,our_OK=cells["all"]["OK"],writer_reported_greedy=176,score_only_greedy_pairs=score_only,literal_contradictions_among_score_eligible=clear_veto,program_union_selected_or_greedy=union))
    return cells["all"]["OK"]

def main():
    tok=Tokenizer.from_file(str(HOME.parent/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'))
    cases=fixtures(tok);n=archive(tok)
    save("checks/filter-fixtures.json",dict(status="PASS",cases=len(cases),writer_examples=cases,archive_OK=n,
         mask_disposition="Explicit user/master rule: body only. Writer L4 marker-inclusive sentence overridden. Native marker/space/digit/EOS never targets; length & selection count total tokens incl EOS.",spec_sha256=sha(SPEC)))
if __name__=="__main__":main()
