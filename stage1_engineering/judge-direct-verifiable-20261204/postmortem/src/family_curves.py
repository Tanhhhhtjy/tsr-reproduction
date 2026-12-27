from pathlib import Path
import csv,sys
from collections import defaultdict
from statistics import mean
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def main():
    rows=[r for r in csv.DictReader((P/'loss-events.csv').open()) if r['kind']=='program']
    groups=defaultdict(list)
    for r in rows:groups[r['family']].append(r)
    out=[]
    for fam,rs in sorted(groups.items()):
        for j in range(8):
            chunk=rs[16*j:16*j+16];assert len(chunk)==16
            out.append(dict(family=fam,family_event_start=16*j+1,family_event_end=16*j+16,first_update=int(chunk[0]['step']),last_update=int(chunk[-1]['step']),observed=16,mean_BT=mean(float(r['loss']) for r in chunk),raw_same_pairs_BT=mean(float(r['raw_loss']) for r in chunk),correct=sum(r['right']=='True' for r in chunk)))
    with (P/'family-curves.csv').open('w') as h:
        w=csv.DictWriter(h,fieldnames=out[0]);w.writeheader();w.writerows(out)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 480" role="img"><title>Program loss over 128 exposures per family</title><rect width="1020" height="480" fill="white"/>']
    def text(x,y,t,size=12):svg.append(f'<text x="{x}" y="{y}" fill="#233642" font-family="DejaVu Sans,sans-serif" font-size="{size}">{t}</text>')
    text(28,30,'Program BT loss by training family (16 exposures per point)',21)
    upper=max(v['mean_BT'] for v in out)+.05
    for n,(fam,_) in enumerate(sorted(groups.items())):
        obs=[x for x in out if x['family']==fam];x=70+(n%3)*328;y=78+(n//3)*169
        text(x,y-11,fam,16)
        for level in [0,.5,1.]:
            if level>upper:continue
            yy=y+106-106*level/upper
            svg.append(f'<path d="M {x} {yy} h 247" stroke="#cfdbe1"/>');text(x-29,yy+3,str(level),10)
        for k,col in [('raw_same_pairs_BT','#ae582d'),('mean_BT','#147d76')]:
            points=' '.join(f"{x+i*35},{y+106-r[k]*106/upper}" for i,r in enumerate(obs))
            svg.append(f'<polyline points="{points}" fill="none" stroke="{col}" stroke-width="2.5"/>')
        text(x,y+124,'1–16');text(x+204,y+124,'113–128')
    text(54,429,'Teal: live pre-update BT       Brown: raw Qwen on identical pairs',14);svg.append('</svg>')
    (P/'family-curves.svg').write_text('\n'.join(svg)+'\n')
if __name__=='__main__':main()
