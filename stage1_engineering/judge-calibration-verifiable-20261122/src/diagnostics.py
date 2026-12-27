"""Explain frozen-reader abstentions and forecast bounds without assigning any new preference label."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
import math

def main():
    lab=read(W/'labels.json');stats=read(W/'results.json')['families'];eta=read(W/'eta.json')['per_family']
    out={}
    for fam in ['A','MATH']:
        counts=Counter();examples={}
        for rid,ass in lab.items():
            if not rid.startswith(fam+'-'):continue
            for a in ass:
                if a['reason']!='ambiguous_or_unparsed_final':continue
                d=read(W/'generations'/f"{rid}-{a['k']}.json")
                line=d['text'].strip().splitlines()[-1].strip()
                end=re.search(r'\bfinal answer\**\s*:\s*\**(.*)',line,re.I)
                if not end:k='no_canonical_final_label_on_last_line'
                elif re.fullmatch(r'\s*\$?\s*-?\d+(?:[.,/]\d+)*\s+[%a-zA-Z]+[.]?\s*',end[1]):k='number_plus_single_unit_or_word'
                elif re.search(r'[a-zA-Z]{2,}',end[1]):k='contains_prose_or_latex'
                else:k='other_rendering_conflict_or_unsupported'
                counts[k]+=1;examples.setdefault(k,[rid,a['k']])
        out[fam]=dict(counts=dict(counts),example_generation_keys=examples)
    v=stats['MATH'];m=eta['MATH'];left=m['independent_frame']-v['sampled'];k=v['dual_verified_prompts']
    # Optimistic bound allows every as-yet-unattempted prompt to supply a close, nonshort negative.
    max_attainable=min(k+left,(v['nonshort_minmax_if_all_retained'][1]+left)*100//55)
    ts=[read(p) for p in (W/'logs').glob('timing-*.json')];seconds=sum(x['wall_seconds'] for x in ts);tokens=sum(x['output_tokens'] for x in ts)
    costs=dict(output_tokens=tokens,active_generation_seconds=seconds,output_tokens_per_second=tokens/seconds,one_model_load_seconds=ts[0]['load_seconds'],peak_sampling_GiB=max(x['peak_device_bytes'] for x in ts)/2**30)
    save('diagnostics.json',dict(abstentions=out,math_frame=dict(remaining=left,optimistic_absolute_ceiling=max_attainable,necessary_additional_mixed_prompts=max(0,m['target']-k),condition='A retained short-only preflight pair may become feasible once combined with longer new negatives; do not extrapolate the rounded cohort guarantee as a mathematical impossibility.'),stage0_gpu=costs,stage0_extraction=filehash(W/'witness.json'),external_fee=0))
if __name__=='__main__':main()
