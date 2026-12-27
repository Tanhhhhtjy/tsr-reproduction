"""Descriptive CPU breakdown only, after sealed gates. No additional judgments and no change of routing."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from tokenizers import Tokenizer
from collections import Counter
def main():
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    dec=lambda ids:tok.decode(ids,skip_special_tokens=False)
    v=read(P/'readouts.json');truth=read(P/'truth.json');c=Counter()
    summary=read(REV/'summary.json')
    assert summary['route']=='STOP_A'
    for k in truth['closed']:
        ids=read(P/'raw'/k/'receipt.json')['output_ids']
        hits=v[k]['hits']
        body=dec(ids[:hits[0]]).rsplit('Score:',1)[0] if hits else dec([i for i in ids if i not in EOS])
        lines=body.strip().splitlines()
        names=[m[1] for s in lines if (m:=re.match(r'^\s*(Check|Claim|Match)\s*:',s))]
        nonempty=[t.strip() for t in lines if t.strip()]
        c['named_order']+=names==['Check','Claim','Match']
        c['separating_blank_lines_only']+=len(nonempty)==3 and all(z.startswith(n+': ') for z,n in zip(nonempty,['Check','Claim','Match'])) and not v[k]['fields']['ordered']
        c['named_triple_then_extra']+=(len(nonempty)==4 and all(z.startswith(n+':') for z,n in zip(nonempty,['Check','Claim','Match'])) and not re.match(r'^(Check|Claim|Match):',nonempty[-1]))
        c['blank_present']+=any(not x.strip() for x in lines)
    logit_rows=sum(x['tokens'] for x in summary['anchor']['directions'].values())
    detail=dict(closed=dict(c),public=summary['public']['all']['missing'],long=summary['public']['long']['missing'],short=summary['public']['short']['missing'],anchor_tokens=logit_rows,technical_verification_total_logit_rows=summary['verification']['tokens']+logit_rows,actual_leases=len(summary['resources']['leases']),gate_recomputed=False)
    write(P/'report-details.json',detail)
    extra=f"""
## 固定分母与行格式核查

闭式 768 个方向中，{c['named_order']} 个按序出现三个命名字段；其中 {c['named_triple_then_extra']} 个在三个字段后、首 Score 前还有第四个非空行。仅去掉空行与行边空白即可得到三行字段的额外方向有 {c['separating_blank_lines_only']} 个。这个描述性计数不改变冻结的三步判定，也不能证明推导内容正确。

公开 287 对中有 {detail['public']} 对至少一侧缺少首 Score，长胜 {detail['long']}/172、短胜 {detail['short']}/115。缺分均在固定分母内计错，公开排对下降同时包含读出缺失的影响。机械锚另存 {logit_rows:,} 行完整 logits，合计核验 {detail['technical_verification_total_logit_rows']:,} 行。[补充读回明细](stage-a/report-details.json)
"""
    for n in ['REPORT.md','REPORT-A.md']:
        p=REV/n;t=p.read_text()
        if extra not in t:p.write_text(t.split('\n## 固定分母与行格式核查')[0].rstrip()+'\n'+extra)
    p=REV/'progress.json';x=read(p);x['resources']=summary['resources'];x['stage_A']=dict(decision_sha256=sha(P/'decision.json'),instruments=summary['instrument_detail'],public=summary['public'],closed=summary['closed'],pool=summary['pool'],anchors=summary['anchor']['rows'],open_witness=summary['open_witness']);write(p,x)
    summary['descriptive_readback']=detail;summary['final_progress']=sha(p);write(REV/'summary.json',summary)
if __name__=='__main__':main()
