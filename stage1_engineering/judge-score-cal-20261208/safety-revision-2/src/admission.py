from common import *
from guard import Admission as ParentGuard,STAGES
class Admission(ParentGuard):
    @classmethod
    def from_seal(cls,hash):
        p=OUT/'protocol-revised-v2.json'
        if not hash or fh(p)!=hash:raise PermissionError('revision not pinned')
        v=read(p);e=read(OUT/'exclusions.json')
        if v['parent_sha256']!=fh(PRE/'protocol-revised.json') or v['cpu_disposition']!='AWAITING_MAIN_ACCEPTANCE':raise PermissionError('unavailable revision')
        for rel,h in v['required_artifacts'].items():
            if fh(OUT/rel)!=h:raise PermissionError('artifact changed')
        units=read(OUT/'private/inventory.json');drop=set(e['excluded_units'])
        rows=[dict(u,id=k) for k,u in units.items() if not k.startswith('legacy_')]
        return cls(rows,drop)
    def dispatch(self,stage,key,unit_id,question,targets,callback):
        if stage not in STAGES or key not in self.index:raise PermissionError('denied before renderer')
        u,i=self.index[key]
        if u['cohort']!='sealed':return super().dispatch(stage,key,unit_id,question,targets,callback)
        if stage!='evaluate' or u['id']!=unit_id or th(question)!=u['question'] or [th(t) for t in targets]!=u['targets']:raise PermissionError('sealed item mismatch')
        return callback(key,question,targets[i])
