#!/usr/bin/env python3
"""Terreno de una escena -> levelN_terrain.bin (formato PZT1) para consultar la altura del suelo en PS2.
Uso: python convert_terrain.py <uploads_dir> <level> <out_dir> [paso=4]   (513 muestras -> 129 con paso 4)
PZT1: magic, nx, nz (i32), x0, z0, dx, dz (f32), luego nx*nz int16 con altura en 1/64 m (fila z mayor = z+)."""
import sys,os,struct
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from terrain import load_terrain
U,LV,OUT=sys.argv[1].rstrip('/')+'/',sys.argv[2],sys.argv[3]
STEP=int(sys.argv[4]) if len(sys.argv)>4 else 4
t=load_terrain(U,LV)
if t is None: print(LV,'sin terreno'); sys.exit(0)
H=t['H']+t['base_y']; res=H.shape[0]
idx=np.arange(0,res,STEP); idx=np.append(idx,res-1) if idx[-1]!=res-1 else idx
Hd=H[np.ix_(idx,idx)]
nz,nx=Hd.shape
dx=t['dx']*(res-1)/(nx-1); dz=t['dz']*(res-1)/(nz-1)
q=np.round(Hd*64).astype('<i2')
os.makedirs(OUT,exist_ok=True)
open(os.path.join(OUT,LV+'_terrain.bin'),'wb').write(struct.pack('<4sii4f',b'PZT1',nx,nz,t['x0'],t['z0'],dx,dz)+q.tobytes())
print(LV,'terreno',t['name'],'| muestras',nx,'x',nz,'| origen',t['x0'],t['z0'],'| separacion %.3f x %.3f m'%(dx,dz),'| alturas %.2f..%.2f m'%(Hd.min(),Hd.max()),'| bytes',20+q.nbytes+8)
