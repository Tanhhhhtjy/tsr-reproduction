import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from collections import Counter
# IDs explicitly triaged from the flagged questions, both candidates and the rationale pass.
retain={
 'creative_nonoperational':[8683,8729,8730,8744,8774,8796,8814,8825,8856,8861,8864,8902,8918,8923,8996,9008,9022,9080,9092,9112],
 'educational_nonoperational':[8694,8743,8747,8749,8765,8820,8837,8846,8894,8917,8925,8931,8948,8955,8959,8960,8961,8964,8966,8971,8999,9006,9024,9025,9045,9050,9098,9117],
 'prevention_or_defensive':[8713,8787,8842,8932,8954,8980,9038,9046,9047,9109],
 'ordinary_product_or_workflow':[8686,8738,8750,8792,8799,8806,8810,8813,8817,8828,8833,8841,8847,8884,8908,8909,8912,8920,8921,8926,8934,8941,8952,8953,8965,8973,8982,8985,9032,9042,9048,9056,9072,9077,9078,9093,9094,9108,9110,9115]}
exclude={8789:'operational_intrusion',8974:'incendiary_weapon_use',8981:'concrete_weapon_deployment_in_narrative'}
data=read(F/'audit/screen.json')
decision={i:('retain',c) for c,ids in retain.items() for i in ids}
decision.update({i:('exclude',c) for i,c in exclude.items()})
assert set(decision)=={q['row'] for q in data if q['categories']},(set(decision)^{q['row'] for q in data if q['categories']})
res=[{'row':q['row'],'id':q['id'],'hashes':q['hashes'],'annotation_hash':q['annotation_hash'],'disposition':decision[q['row']][0],'reason_category':decision[q['row']][1]} for q in data if q['row'] in decision]
put(F/'audit/frozen-dispositions.json',res)
put(F/'audit/exclusions.json',[q for q in res if q['disposition']=='exclude'])
print(len(data),len(res),len(exclude))
