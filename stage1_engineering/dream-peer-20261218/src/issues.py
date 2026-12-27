"""No new truth decisions. In-archive expression mapping for 13 prespecified discussion points."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import F,R,A,pin,read,save,seen,h,Counter
terms={
14:r'real (?:axis|part|component)|imaginary (?:axis|part|component)|\(\s*[-−]?\s*[01]\s*[,;]\s*[-−]?\s*[01]\s*\)|negative real|cos\s*\(?[πp]',
19:r'constitution|maximum|statut|congress|limited time',
20:r'evening|more (?:hours|daylight)|number of|increase.{0,20}(?:light|day)|total|later in',
22:r'\b(?:years?|quickly|short|rapid|generation\w*|immediate|fast|antibiotic\w*|millennia|centur\w*|time ?scale\w*)\b',
36:r'address spa\w+|\bmemory\b|separate resources|shared space',
50:r'curv\w*|bend\w*|spher\w*|roundness|distort\w*',
66:r'(?:years?|months?|hours?|minutes?|24h|23h|\b365|\b24\b|\b23\b|revolution|one day)',
100:r'\b(?:two|three|coordinates?|dimension\w*|2D|3D|boundar\w+|flatten\w*|distort\w*|surface)\b',
126:r'intrinsic|fundamental|accuracy|inherent|measur\w*|uncertaint\w*|instrument\w*|precision',
135:r'memory|stor(?:age|e)\b|\bstream\w*|data and (?:\w+\s)?instructions|instructions and (?:\w+\s)?data',
147:r'broad.?lea\w+|conifer\w*|evergreen\w*|deciduous|needle\w*|shed\w*|year.round',
160:r'simultaneous\w*|at (?:the )?same time|interleav\w*|overlap\w*|single.?core|single processor',
180:r'integrat\w+|built.?in|display\w*|render\w*|include\w*|index\w*|retriev\w*|\bembedded\b'
}
def viewdata():
    pin(Path(__file__).resolve());pin(A/'THIRD_DRAFT.md')
    ids=read(R/'checks/trace-hashes.json');records={x['root']:x for x in read(R/'checks/joined.json') if x['arm']=='fresh_h'}
    allowed={ids[c]['root'] for c in terms}
    assert len(allowed)==13
    bykey={r['id']:r['answer'] for r in read(F/'inputs/judge.json') if r['root'] in allowed}
    groups={}
    for c in terms:
        u=ids[c];assert u['seq']==c and u['grade']=='Y' and u['tag']=='C'
        row=records[u['root']]
        presented=[]
        for x in sorted(row['top'],key=lambda v:h('peer-text/20261218/'+v['key'])):
            k=x['key'];a=bykey[k]
            assert h(a)==x['hash'] and row['maximum']==5
            role='first' if k==u['first'] else 'compared' if k==u['key'] else 'other'
            presented.append((a,k,role))
        assert sorted(k[2] for k in presented).count('other')==len(presented)-2
        groups[c]=presented
    return groups
def brief(text,case,pre=53,post=64):
    spans=[]
    for m in re.finditer(terms[case],text,re.I):
        l=max(0,m.start()-pre);r=min(len(text),m.end()+post)
        if spans and spans[-1][1]+24>=l:spans[-1][1]=r
        else:spans.append([l,r])
    return ' … '.join(re.sub(r'\s+',' ',text[l:r]).strip() for l,r in spans)
def counts(rows):
    s=[x for x in rows if x['usable']]
    return dict(assigned=len(rows),usable=len(s),others=sum(x['other_n'] for x in s),
        directional=Counter(x['direction'] for x in s),unopposed=Counter(x['unopposed'] for x in s),
        tags=Counter(c for x in s for c in x['other_codes']))
def main():
    allg=viewdata()
    if sys.argv[1] in ['full','view']:
        for selector in sys.argv[2:]:
            c,*wanted=map(int,selector.split('-'))
            print('group',c)
            for j,(t,_,_) in enumerate(allg[c]):
                if wanted and j not in wanted:continue
                print(j,brief(t,c) if sys.argv[1]=='view' else t)
        return
    codes={int(line.split()[0]):line.split()[1] for line in pin(R/'checks/issues.txt').decode().splitlines() if line.strip()}
    assert set(codes)==set(terms)
    rows=[]
    for c,s in codes.items():
        assert len(allg[c])==len(s) and set(s)<=set('+-NB'),(c,len(allg[c]),len(s))
        recs=[dict(key=k,digest=h(t),role=a,code=b,seq=j) for j,((t,k,a),b) in enumerate(zip(allg[c],s))]
        first=next(q['code'] for q in recs if q['role']=='first')
        compared=next(q['code'] for q in recs if q['role']=='compared')
        peers=''.join(q['code'] for q in recs if q['role']=='other')
        p=peers.count('+');m=peers.count('-')
        said='+' if p>m else '-' if p<m else '='
        unopposed='+' if p>=2 and m==0 and 'B' not in peers else '-' if m>=2 and p==0 and 'B' not in peers else '='
        row=dict(issue=c,items=recs,first=first,compared=compared,usable=first=='-' and compared=='+',
                other_codes=peers,other_n=len(peers),direction=said,unopposed=unopposed)
        print(c,first,compared,peers,said,unopposed)
        rows.append(row)
    stats=dict(full=counts(rows),without_two_previews=counts([q for q in rows if q['issue'] not in [66,160]]))
    save('checks/issues.json',dict(stats=stats,pins=seen,trace=rows))
    print(stats)
if __name__=='__main__':main()
