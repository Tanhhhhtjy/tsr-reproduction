"""Mechanical text classification of official missing marks; never compute alternative utilities."""
from pathlib import Path
import sys,re
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from transformers import AutoTokenizer
def main():
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    rows=read(P/'readouts.json');counts={g:Counter() for g in ['anchor','closed']};details={}
    for k,v in rows.items():
        if v['u'] is not None:continue
        r=read(P/'raw'/k/'receipt.json');ids=r['output_ids'];eos=ids[-1] in EOS
        text=tok.decode(ids[:-1] if eos else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        last=text.rstrip().split('\n')[-1]
        m=re.search(r'Score: [0-5]\Z',last)
        if m and last[:m.start()].strip():type_='literal_inline_at_end'
        elif m:type_='indented_at_end'
        elif (period:=re.search(r'Score: [0-5]\.\Z',last)) and last[:period.start()].strip():type_='literal_inline_at_end_period'
        elif re.search(r'(?i)score\s*[:：]\s*[^\n]*[0-5]',last):type_='other_final_line_score'
        elif re.search(r'(?i)\bscore\b',text):type_='score_word_elsewhere'
        else:type_='no_score_word'
        counts[v['group']][type_]+=1;details[k]=dict(stop=r['stop'],category=type_)
    write(P/'format-forensics.json',dict(counts=counts,per_missing_key=details,alternative_ranking_computed=False))
if __name__=='__main__':main()
