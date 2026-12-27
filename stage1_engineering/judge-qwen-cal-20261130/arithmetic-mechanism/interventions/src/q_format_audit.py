"""Separate arithmetic results from missing the precommitted Expected header; never regrade the primary endpoint."""
from pathlib import Path
import re,sys
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
models={}
for model in ['base','Cal','B0']:
    z=read(F/'checks'/(model+'-readouts.json'));counts={}; rows=[]
    for glyph in ['U','A']:
        counter=Counter()
        for s in read(F/'protocol.json')['panel']:
            for b in [s['c']-s['d'],s['c']+s['d']]:
                key=f"{s['id']}_{b}_{glyph}_Q";a=z[key];canon=a['qval'];text=a['text'].strip()
                if canon is not None:tag='strict_correct' if canon==s['c'] else 'strict_wrong'
                elif a['eos'] and re.fullmatch(r'[+-]?\d+',text):tag='bare_correct' if int(text)==s['c'] else 'bare_wrong'
                else:tag='other_or_unfinished'
                counter[tag]+=1;rows.append(dict(key=key,category=tag,gold=s['c'],text=text,eos=a['eos']))
        counts[glyph]=dict(counter)
    models[model]=dict(counts=counts,rows=rows)
put(F/'checks/q-format.json',dict(description='Secondary mechanical categorization, primary Q always requires a unique Expected integer with EOS; bare integer alone is strictly invalid.',models=models))
