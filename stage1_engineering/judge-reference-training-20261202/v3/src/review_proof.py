"""Exercise ballot validation only on invented IDs/questions and schema fixtures."""
import copy,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eligibility import *
def main():
    pub=[dict(id='fixture-'+str(i),bucket=BUCKETS[i%5],cue=i%3==0,split='train',question=f'Fixture item {i}.') for i in range(725)]
    obj=[dict(id='fixture-program-'+str(i),question=f'Fixture program {i}.') for i in range(492)]
    def vote(r,i,k):
        label=LABELS[i%5] if i<725 else 'C_SELF'
        return dict(blind_id=k,label=label,open_witnesses=['An example.','A counterexample.'] if label=='O_OPEN' else [],
            quantified_open_constraint=label=='O_OPEN' and i%2==0, code_or_formal_artifact=label=='O_OPEN' and i%3==0,context_used=[],reason_code='schema fixture',
            deliverables=[dict(kind='open' if label=='O_OPEN' else 'unresolved' if label in ('U','H_MIX') else 'fixed',description='fixture')])
    blocks=[]
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        temp=Path(tmp);dummy=h('fixture-only')
        for role in ('a','b'):
            v=[];m=[];p=[]
            for i,r in enumerate(pub+obj):
                k=h(role+r['id'])[:24];v.append(vote(r,i,k));m.append(dict(blind_id=k,id=r['id'],question_sha256=h(r['question'])));p.append(dict(blind_id=k,question=r['question']))
            pk,mp,vt=[temp/(role+n) for n in ('packet','map','vote')]
            jl(pk,p if role=='a' else p[::-1]);jl(mp,m);jl(vt,v[::-1])
            receipt=dict(packet_sha256=sha(pk),votes_sha256=sha(vt),protocol_sha256=dummy,schema_sha256=sha(PILOT/'fields.schema.json'))
            blocks.append(align(pk,mp,vt,receipt,dummy))
            try:align(pk,mp,vt,dict(receipt,votes_sha256='0'*64),dummy)
            except ValueError:pass
            else:raise AssertionError('hash mismatch accepted')
        a,b=blocks;result=assess(pub,obj,a,b)
        assert result['public_gate'] and result['attribute_gate'] and result['program_joint']==492
        assert len(result['confusion'])==5 and result['quantified']['n']==145
        for r in pub:
            a[r['id']]['label']='O_OPEN';b[r['id']]['label']='H_MIX'
        assert not assess(pub,obj,a,b)['public_gate']
        anon=disputes(pub,a,b)
        assert len(anon)==725 and all(set(r)=={'case','question','unordered_labels'} for r in anon)
        b[obj[1]['id']]['label']='U';assert assess(pub,obj,a,b)['program_joint']==491
    save(E/'review-fixtures.json',dict(fictional_only=True,rows_per_side=1217,distinct_orders_and_ids=True,invalid_vote_hashes_rejected=2,actual_votes=0,undefined_or_low_kappa_fails=True,program_U_veto=True,anonymity_no_author_or_free_text=True))
if __name__=='__main__':main()
