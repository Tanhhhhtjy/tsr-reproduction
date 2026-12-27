"""A standalone integer witness for the pinned TRL indexing expression.
No libraries or data are required. This is not the original library implementation.
"""
def counted(rows,*,stop=False,fixed=False):
    width=max(p for p,a,b in rows)+max(max(a,b)for p,a,b in rows)
    # after flush-left, each row has p+completion visible cells
    first=max(p+max(a,b)for p,a,b in rows)
    if fixed:
        end=first
    else:
        sentinel=first if first<width else width+1
        end=sentinel-1
    def amount(prompt,x):
        # The optional stop control applies only to verified ... EOS LF EOS suffixes.
        return min(x-2 if stop else x,end-prompt)
    return [(amount(p,a),amount(p,b))for p,a,b in rows]
if __name__=='__main__':
    pair=(5,11,10)
    a=(3,9,8)
    b=(6,9,8)
    choices=[[pair],[pair,a,a,a],[pair,b,a,a]]
    for label,kw,ref in [('pinned',{},[(11,10),(11,10),(10,10)]),
            ('retain_all',{'fixed':True},[(11,10)]*3),
            ('first_end',{'stop':True},[(9,8)]*3)]:
        row=[counted(d,**kw)[0]for d in choices]
        assert row==ref
        print(label,row)
