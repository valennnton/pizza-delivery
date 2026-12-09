#!/usr/bin/env python3
"""Extrae BoxColliders (triggers y bloqueos) de una escena Unity 3.5 a un .h para PS2.
Uso: python convert_colliders.py <uploads_dir> <level> <out_dir>
Cada caja = OBB (centro mundo, 3 ejes, semi-extensiones), flag trigger y script asociado."""
import sys,os,struct,re
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import scenes
U,LV,OUT=sys.argv[1].rstrip('/')+'/',sys.argv[2],sys.argv[3]
scenes.U=U
from scenes import load_level
def qmat(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
d,gos,tr,mb=load_level(LV); b=d['b']
wc={}
def world(tid):
    if tid in wc: return wc[tid]
    t=tr[tid]; M=np.eye(4); M[:3,:3]=qmat(t['rot'])*np.array(t['scale'])[None,:]; M[:3,3]=t['pos']
    if t['parent'] in tr: M=world(t['parent'])@M
    wc[tid]=M; return M
go2tr={t['go']:tid for tid,t in tr.items()}
scripts={}
for m in mb.values(): scripts.setdefault(m['go'],[]).append(m['script'])
KNOWN=['DoorOpenClose','upstairMessage','seeEnemy','PlacePizza','lobbyTrigger','cupboardSearch','attendPhone','itsFromUpstairsMessage','attendCell','roomTrigger','pizzaPile','enemyFollow']
rows=[]
for o in d['objs']:
    if o[3]!=65: continue
    go=struct.unpack_from('<ii',b,o[1])[1]; g=gos.get(go)
    if not g or go not in go2tr: continue
    trig=b[o[1]+16]; size=np.array(struct.unpack_from('<3f',b,o[1]+20)); cen=np.array(struct.unpack_from('<3f',b,o[1]+32))
    W=world(go2tr[go]); c=(W@np.array([*cen,1.0]))[:3]
    sc=np.sqrt((W[:3,:3]**2).sum(0)); R=W[:3,:3]/sc[None,:]
    half=size*sc*0.5
    sl=[s for s in scripts.get(go,[]) if s in KNOWN]
    rows.append(dict(name=g['name'],trig=trig,script=sl[0] if sl else None,c=c,R=R,h=half))
P=LV.upper()
out=[f'/* AUTOGENERADO por tools/convert_colliders.py ({LV}). No editar. */',
     f'#ifndef {P}_COLLIDERS_H\n#define {P}_COLLIDERS_H','#include "pz_collide.h"']
used=sorted({r['script'] for r in rows if r['script']})
out.append('/* scripts del juego que se disparan con cada caja */')
for s in used: out.append(f'#define PZ_SCRIPT_{s.upper()} {KNOWN.index(s)+1}')
out.append(f'static const pz_obb {LV}_boxes[] = {{')
for r in rows:
    ax=','.join('%.5ff'%v for v in r['R'].T.reshape(-1))   # ejes como filas: X,Y,Z locales en mundo
    sid=('PZ_SCRIPT_'+r['script'].upper()) if r['script'] else '0'
    out.append('  {{%.4ff,%.4ff,%.4ff},{%s},{%.4ff,%.4ff,%.4ff},%d,%s}, /* %s */'%(*r['c'],ax,*r['h'],r['trig'],sid,re.sub(r'[^A-Za-z0-9_@ ]','_',r['name'])))
out.append('};')
out.append(f'#define {P}_NBOXES {len(rows)}')
out.append('#endif')
os.makedirs(OUT,exist_ok=True)
open(os.path.join(OUT,f'{LV}_colliders.h'),'w').write('\n'.join(out)+'\n')
print(LV,len(rows),'cajas,',sum(1 for r in rows if r['trig']),'triggers')
