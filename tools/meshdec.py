import struct, sys
sys.path.insert(0,'/home/claude/work')
import numpy as np
def rstr(b,p):
    n=struct.unpack_from('<I',b,p)[0]; s=b[p+4:p+4+n].decode('utf8','replace'); p+=4+n; p=(p+3)&~3; return s,p
CH=[(1,12),(2,12),(4,4),(8,8),(16,8),(32,16)]  # pos,normal,color,uv0,uv1,tangent
def stride_for(mask): return sum(sz for bit,sz in CH if mask&bit)
def decode_mesh(b,off,size):
    end=off+size
    name,p=rstr(b,off)
    nsub=struct.unpack_from('<I',b,p)[0]; p+=4
    subs=[]
    for i in range(nsub):
        fb,ic,strip,tc,fv,vc=struct.unpack_from('<6I',b,p); aabb=struct.unpack_from('<6f',b,p+24); p+=48
        subs.append(dict(firstByte=fb,indexCount=ic,strip=strip,tri=tc,firstVert=fv,vertCount=vc))
    # locate vertexdata robustly
    vd=None
    for q in range(p,end-80,4):
        mask,vc=struct.unpack_from('<II',b,q)
        if mask==0 or mask>63 or vc==0 or vc>200000: continue
        m0,o0,s0,_=struct.unpack_from('<4I',b,q+8)
        if m0!=mask or o0!=0 or s0!=stride_for(mask): continue
        dsz=struct.unpack_from('<I',b,q+8+64)[0]
        if dsz==vc*s0: vd=(q,mask,vc,s0); break
    if vd is None: return None
    q,mask,vc,stride=vd
    data=np.frombuffer(b,dtype=np.uint8,count=vc*stride,offset=q+8+64+4).reshape(vc,stride)
    # index buffer: between submesh table and vertexdata; find u32 size N with N==sum(indexCount)*2
    total=sum(s['indexCount'] for s in subs)
    idx=None
    for r in range(p,q,4):
        n=struct.unpack_from('<I',b,r)[0]
        if n==total*2 or (total*2<=n<=total*2+3):
            idx=np.frombuffer(b,dtype='<u2',count=total,offset=r+4); break
    fields={}
    o=0
    for bit,sz in CH:
        if mask&bit:
            fields[bit]=(o,sz); o+=sz
    def f32(bit,n):
        o,sz=fields[bit]; return data[:,o:o+sz].copy().view('<f4').reshape(vc,n)
    tris=[]; sub_tris=[]
    for sm in subs:
        a=sm['firstByte']//2; ids=idx[a:a+sm['indexCount']].astype(np.int64)
        if sm['strip']==2:
            t=[]
            for i in range(len(ids)-2):
                x,y,z=ids[i],ids[i+1],ids[i+2]
                if x==y or y==z or x==z: continue
                t.append((x,y,z) if i%2==0 else (y,x,z))
            t=np.array(t,dtype=np.int64).reshape(-1,3)
        else:
            t=ids[:len(ids)//3*3].reshape(-1,3)
        sub_tris.append(t); tris.append(t)
    out=dict(name=name,subs=subs,vc=vc,idx=idx,mask=mask,stride=stride,sub_tris=sub_tris,tris=np.concatenate(tris) if tris else np.zeros((0,3),int))
    out['pos']=f32(1,3)
    if 2 in fields: out['nrm']=f32(2,3)
    if 8 in fields: out['uv0']=f32(8,2)
    if 16 in fields: out['uv1']=f32(16,2)
    return out
if __name__=='__main__':
    from unity9 import parse
    import collections
    U='/mnt/user-data/uploads/'
    tot_v=0;tot_t=0;fail=0
    stats=[]
    for f in ['sharedassets2.assets','sharedassets3.assets']:
        d=parse(U+f)
        for o in d['objs']:
            if o[3]==43:
                m=decode_mesh(d['b'],o[1],o[2])
                if m is None or m['idx'] is None: fail+=1; print('FAIL',rstr(d['b'],o[1])[0]); continue
                ok = m['idx'].max()<m['vc']
                tot_t+=0
                stats.append((m['name'],m['vc'],len(m['tris']),ok,m['mask'],[s['strip'] for s in m['subs']]))
                tot_v+=m['vc'];tot_t+=len(m['tris'])
    print('meshes',len(stats),'fail',fail,'verts',tot_v,'tris',tot_t)
    stats.sort(key=lambda s:-s[2])
    for s in stats[:25]: print(s)
    print('bad idx:',[s[0] for s in stats if not s[3]][:10])
    print(collections.Counter(s[4] for s in stats))
