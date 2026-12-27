"""Render the nonoverlapping bin means without smoothing or scientific dependencies."""
import json,math
from pathlib import Path
P=Path(__file__).resolve().parents[1]
data=json.loads((P/'losses.json').read_bytes())
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 630" role="img"><title>Archived pre-update losses</title><rect width="1100" height="630" fill="white"/>']
def line(x1,y1,x2,y2,color):
    svg.append(f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" stroke="{color}"/>')
def label(x,y,text,size=13,align='start',color='#22313b'):
    svg.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" font-size="{size}" text-anchor="{align}" fill="{color}">{text}</text>')
series=[('Program BT','Program-event index',data['program_64event_bins'],768),('Human preference BT','Optimizer step',data['other_stream_step_bins']['human'],1277),('Dialogue KL','Optimizer step',data['other_stream_step_bins']['dialogue'],1277),('Post-digit score KL','Optimizer step',data['other_stream_step_bins']['score'],1277)]
label(36,34,'Mean per observed event, before the optimizer update',21)
for idx,(title,xlabel,arr,end) in enumerate(series):
    x=76+(idx%2)*535;y=87+(idx//2)*251;w=428;h=150
    vals=[r['mean'] for r in arr]
    reference=[r['raw_same_pairs'] for r in arr] if idx==0 else []
    top=max(vals+reference)*1.08
    label(x,y-13,title,17)
    for j in range(5):
        yy=y+h*j/4;line(x,yy,x+w,yy,'#d9e1e6');label(x-7,yy+4,f'{top*(1-j/4):.4g}',11,'end')
    for vs,col in [(vals,'#147d76'),(reference,'#b35722')]:
        if not vs:continue
        points=[(x+w*(i+.5)/12,y+h*(1-v/top)) for i,v in enumerate(vs)]
        pp=' '.join(f'{a:.2f},{b:.2f}' for a,b in points)
        svg.append(f'<polyline points="{pp}" fill="none" stroke="{col}" stroke-width="2.4"/>')
        for a,b in points:svg.append(f'<circle cx="{a}" cy="{b}" r="3.1" fill="{col}"/>')
    for frac in (0,.5,1):label(x+w*frac,y+h+19,str(1 if frac==0 else int(end*frac)),12,'middle')
    label(x+w/2,y+h+39,xlabel,13,'middle')
line(55,590,85,590,'#147d76');label(94,595,'Live, 12 consecutive bins',14)
line(435,590,465,590,'#b35722');label(474,595,'Raw Qwen, same program pairs',14)
svg.append('</svg>');(P/'loss-curves.svg').write_text('\n'.join(svg)+'\n')
