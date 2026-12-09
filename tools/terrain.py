"""Lectura de TerrainData de Unity 3.5 (heightmap 16 bits). Usado por convert_terrain.py y convert_scene.py."""
import os,sys,struct
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from unity9 import parse
from meshdec import rstr
def load_terrain(U,level):
    """devuelve dict(H=alturas en metros [nz,nx], x0,z0 (origen mundo), dx,dz (m por muestra), name) o None"""
    sc=parse(U+level); b=sc['b']; ext=sc['ext']
    gos={}
    for o in sc['objs']:
        if o[3]==1:
            p=o[1]; n=struct.unpack_from('<I',b,p)[0]; p+=4
            comps=[struct.unpack_from('<iii',b,p+12*i) for i in range(n)]; p+=12*n+4
            nm,p=rstr(b,p); gos[o[0]]=(nm,comps)
    col=[o for o in sc['objs'] if o[3]==154]
    if not col: return None
    o=col[0]; go=struct.unpack_from('<ii',b,o[1])[1]
    fid,pid=struct.unpack_from('<ii',b,o[1]+o[2]-12+4) if False else struct.unpack_from('<ii',b,o[1]+20)
    fname=ext[fid-1] if fid else level
    # posicion del GameObject (Transform)
    tpid=[c[2] for c in gos[go][1] if c[0]==4][0]
    to=[x for x in sc['objs'] if x[0]==tpid][0]
    px,py,pz=struct.unpack_from('<3f',b,to[1]+8+16)
    d=parse(U+fname); tb=d['b']
    td=[x for x in d['objs'] if x[0]==pid and x[3]==156][0]
    raw=tb[td[1]:td[1]+td[2]]
    res=struct.unpack_from('<i',raw,len(raw)-24)[0]
    sx,sy,sz=struct.unpack_from('<3f',raw,len(raw)-12)
    off=None
    for q in range(0,len(raw)-8,4):
        if struct.unpack_from('<i',raw,q)[0]==res*res: off=q; break
    assert off is not None,'no encontre el array de alturas'
    H=np.frombuffer(raw,'<u2',res*res,off+4).reshape(res,res).astype(np.float64)/32766.0*sy
    name,_=rstr(tb,td[1])
    return dict(H=H,x0=px,z0=pz,dx=sx,dz=sz,name=name,base_y=py)
