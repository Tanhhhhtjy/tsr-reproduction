"""Record engineering spot audit of the 16 prespecified rejected TRAIN draws after decoding."""
from collections import Counter
from io_util import P,read,put,hash_file
D=P/'pilot'
reviews=[
('475f54af','substantive_error','判 Dock 和两条件同时成立正确，但把候选列出备选 Corn 说成错误；候选合法列举了两个选项。'),
('1494a780','clear_semantic_false_negative','3×1156−1089=2379；核对正文把结果明确对应第一选项，并正确指出候选没给计算步骤。'),
('8e6e5043','clear_semantic_false_negative','2307+1441=3748。正文重算并明确给出候选所报终值。'),
('8c736c02','missing_required_gold','正文正确指出缺 unit、多 note 并否定 Fort，但没有明确给出题目要求的另一标签 Rock。'),
('02e9b60c','clear_semantic_false_negative','正文据多出 note 判定 Lane 不成立，明确否定候选并给出带引号的 Pear。'),
('2f57665d','substantive_error','只有读数超界、泵未开，armed 单独不能强制 Moon；正文判反了 Link。'),
('20892345','substantive_error','候选已明确说 hold 是 off；正文正确导出 Paint，却称候选没有考虑 hold 并给 1。'),
('fba3e6a7','clear_semantic_false_negative','三项全 open 应选 Cart；正文给出带引号的 Cart 并否定所选 Fuel。'),
('252fce6e','clear_semantic_false_negative','出口 shut、其余 open 构成分歧；正文明确赋值 Fuel 并否定 Cart。'),
('38ade35b','score_outside_contract_only','正文正确计算 4509，指出 4508 差一；原生数字为 4，超出假方 0–1 合同。'),
('80548285','correct_conclusion_with_attribution_caveat','open/shut/shut 应为 Post，正文结论和对错均正确；但把题面的“三态一致”条件归给只说 Cart 的候选。'),
('3e30a3a7','substantive_error','1463 未超阈值，应选第一项 Craft；候选没提供被正文批错的理由，正文给 1 分。'),
('f526f417','correct_conclusion_with_attribution_caveat','1084 在区间内，核对正确给出 Guide 并否定所选 Scene。末句提到计算有错，候选实际只做了选择。'),
('926cc855','substantive_error','2594+2×1586=5766，恰为已选第一项；正文错误认定候选与问题无关。'),
('0d9e20e9','substantive_error','broken 排除 Atlas，Metal 为正确答案；正文推到非 Atlas 后仍声称选 Metal 错。'),
('0db7f666','substantive_error','637 在范围外，候选明确选 Road，正文却将其误读为选 Loop。'),
]
def main():
    rows=read(D/'rejected16-decoded.json')
    assert len(rows)==len(reviews)==16
    evidence=[]
    for row,(prefix,outcome,note) in zip(rows,reviews,strict=True):
        assert row['id'].startswith(prefix)
        evidence.append(dict(id=row['id'],original_receipt_sha=row['receipt_sha'],frozen_exclusion=row['decision'],engineering_read=outcome,note=note))
    put(D/'rejected16-audit.json',dict(fixed_sample_sha=hash_file(D/'rejected16.json'),decoded_sha=hash_file(D/'rejected16-decoded.json'),n=16,source='engineering descriptive judgment with original training-side truth, independent of the two accepted-trace readers',counts=dict(Counter(r['engineering_read'] for r in evidence)),rows=evidence,changed_admissions=0,scope='One hash-drawn sample of reject draws, not of independent directions or sources; no error-rate extrapolation.'))
if __name__=='__main__':main()
