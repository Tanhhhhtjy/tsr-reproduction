import math
def sign(x):return (x>0)-(x<0)
def compare_gap(cache,full,threshold):
    if not all(map(math.isfinite,(cache,full,threshold))) or threshold<0:raise ValueError('invalid gap')
    outside=abs(cache)>threshold
    flip=sign(cache)!=sign(full)
    return {'outside':outside,'flip':flip,'protected_failure':outside and flip}
def hard(r,tokens,mark,stop,row_hash,physical,prediction):
    return (tokens==r['ids'] and mark==r['j'] and stop==r['stop'] and row_hash==r['hash']
            and physical==r['physical'] and prediction==len(r['x'])+r['j']-1)
def binding(r,bind,pos):
    return bind==r['full_binding'] and pos==len(r['x'])+r['j']-1
def limits_from(rows):
    if len(rows)!=256:raise ValueError('incomplete calibration')
    return [max(abs(p['g_full'][i]-p['g_cache'][i]) for p in rows) for i in (0,1)]
