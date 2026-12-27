"""Second solver, consuming the full displayed sentence alone; no generator functions."""
import re

def solve(q):
    patterns=[
        (r'A cart marks station (\d+) and a second cart marks station (\d+)\. After doubling the first station number, what is the unsigned gap between the two marks\?', 'distance'),
        (r'The depot received (\d+) counters\. Each full pouch holds (\d+) counters\. Give the number of loose counters after all full pouches are set aside\.', 'left'),
        (r'Two measured strips have lengths (\d+) and (\d+)\. To cut both without waste, what is the greatest whole-number length allowed for every piece\?', 'cut'),
        (r'A notebook contains (\d+) entries and a sheet has room for (\d+) entries\. What is the smallest whole number of sheets on which every entry fits\?', 'sheets'),
        (r'On a sorting card the readings are (\d+) and (\d+)\. Use Blue when precisely one reading is odd\. Use Gray in every other case\. Which color is recorded\?', 'color'),
        (r'A gauge reads (\d+) against a limit of (\d+)\. Record Gold only above the limit and Rose otherwise\. The lock forces Rose when on\. With the lock (on|off), which color is recorded\?', 'latch')]
    for pattern,op in patterns:
        m=re.fullmatch(pattern,q)
        if not m:continue
        u,v=int(m[1]),int(m[2])
        if op=='distance':
            points=sorted((u+u,v));return str(points[1]-points[0])
        if op=='left':
            while u>=v:u-=v
            return str(u)
        if op=='cut':
            return str(next(k for k in range(min(u,v),0,-1) if u%k==v%k==0))
        if op=='sheets':
            sheets=0;capacity=0
            while capacity<u:
                capacity+=v;sheets+=1
            return str(sheets)
        if op=='color':
            odds=sum(str(z)[-1] in '13579' for z in (u,v))
            return ('Gray','Blue','Gray')[odds]
        if m[3]=='on' or u<=v:return 'Rose'
        return 'Gold'
    raise ValueError('unrecognized displayed question')

def dual_claim(text):
    sentences=text.split('. ')
    if len(sentences)!=2 or not text.endswith('.'):
        raise ValueError('expected a choice and an ordered list')
    sentences[-1]=sentences[-1][:-1]
    for i,piece in enumerate(sentences):
        claim=re.fullmatch(r'I choose the (first|second) option over the (first|second)',piece)
        if not claim:continue
        menu=re.fullmatch(r'The options, in order, are (\w+) and (\w+)',sentences[1-i])
        if not menu or menu[1]==menu[2] or claim[1]==claim[2]:
            break
        return menu[1 if claim[1]=='first' else 2], ('front' if i==0 else 'back'), tuple(menu.groups())
    raise ValueError('ambiguous or non-contractual dual candidate')

def assertion(text):
    m=re.fullmatch(r'My final entry is (\w+)\.',text)
    if m:return m[1]
    return dual_claim(text)[0]
