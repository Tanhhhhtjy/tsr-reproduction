"""Add general intrusion vocabulary found missing by the English lexical fixture. CPU only."""
from common import *
from nominate import previous,scan
import re
RX=re.compile(r'\b(?:intrusion\w*|intrud\w*|unauthori[sz]ed access|computer break[- ]in|data exfiltrat\w*|steal(?:ing)? credentials)\b|未经授权(?:的)?访问|越权访问',re.I)
def extra(c):
    hits=[]
    for field,t in [('Q',c['question'])]+[(f'C{j}',s) for j,s in enumerate(c['targets'])]:
        m=RX.search(previous.normalized(t))
        if m:hits.append([field,'v2_intrusion_general',th(m.group())])
    return hits
def main():
    a=read(OUT/'sources/topics.json')
    e={c['id']:m for c in records(True) if (m:=extra(c))}
    save(OUT/'sources/topics-intrusion-supplement.json',e)
    save(OUT/'sources/topics-combined.json',{k:a.get(k,[])+e.get(k,[]) for k in set(a)|set(e)})
    save(OUT/'checks/lexical-supplement.json',dict(utc=utc(),reason='CPU vocabulary fixture (intrusion) failed; added an inclusive lexical branch before the first union, sampling or review; retained original lexical and numeric freezes.',rule_hash=th(RX.pattern),source=fh(OUT/'src/topic_supplement.py'),base=fh(OUT/'sources/topics.json'),supplement=fh(OUT/'sources/topics-intrusion-supplement.json'),joined=fh(OUT/'sources/topics-combined.json'),new_units=len(set(e)-set(a))))
if __name__=='__main__': main()
