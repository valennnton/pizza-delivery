#!/usr/bin/env python3
"""Convierte los MeshCollider de una escena Unity 3.5 a una rejilla 2.5D de colision (formato PZG1).
Uso: python convert_grid.py <uploads_dir> <level> <out_dir> [cell=0.5]
Por celda: hasta 3 'pisos' (altura) + bit de bloqueado por piso (pared a la altura del cuerpo o techo bajo).
Jugador: alto 2.0, escalon 0.4, pendiente max 45 grados (ny>0.7 = suelo)."""
import sys,os,struct,collections
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import scenes
U,LV,OUT=sys.argv[1].rstrip('/')+'/',sys.argv[2],sys.argv[3]
CS=float(sys.argv[4]) if len(sys.argv)>4 else 0.5
scenes.U=U
from scenes import load_level
from unity9 import parse
from meshdec import decode_mesh, rstr
STEP,HEIGHT,NL=0.4,2.0,3
def qmat(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
d,gos,tr,mb=load_level(LV); b=d['b']; ext=d['ext']
wc={}
def world(tid):
    if tid in wc: return wc[tid]
    t=tr[tid]; M=np.eye(4); M[:3,:3]=qmat(t['rot'])*np.array(t['scale'])[None,:]; M[:3,3]=t['pos']
    if t['parent'] in tr: M=world(t['parent'])@M
    wc[tid]=M; return M
go2tr={t['go']:tid for tid,t in tr.items()}
# activo? (GameObject: ... nombre, tag u16, isActive u8)
active={}
for o in d['objs']:
    if o[3]==1:
        p=o[1]; n=struct.unpack_from('<I',b,p)[0]; p+=4+12*n+4; nm,p=rstr(b,p); active[o[0]]=b[p+2]
files={}
def F(n):
    if n not in files: files[n]=parse(U+n)
    return files[n]
mesh_cache={}
def get_mesh(fname,pid):
    k=(fname,pid)
    if k in mesh_cache: return mesh_cache[k]
    m=None
    if 'default' in fname:
        if pid==10209:  # Plane de Unity: 10x10 en XZ
            P=np.array([[-5,0,-5],[5,0,-5],[5,0,5],[-5,0,5]],float); N=np.tile([0,1.0,0],(4,1))
            m=dict(pos=P,nrm=N,tris=np.array([[0,2,1],[0,3,2]]))
        else: print('AVISO malla por defecto no soportada',pid)
    else:
        dd=F(fname)
        for o in dd['objs']:
            if o[0]==pid and o[3]==43: m=decode_mesh(dd['b'],o[1],o[2])
    mesh_cache[k]=m; return m
tris_w=[]
skipped=collections.Counter()
for o in d['objs']:
    if o[3]!=64: continue
    go=struct.unpack_from('<ii',b,o[1])[1]
    if not active.get(go,1): skipped['inactivo']+=1; continue
    if b[o[1]+16]: skipped['trigger']+=1; continue
    if go not in go2tr: continue
    fid,pid=struct.unpack_from('<ii',b,o[1]+24)
    m=get_mesh(ext[fid-1] if fid else LV,pid)
    if m is None: skipped['sin malla']+=1; continue
    W=world(go2tr[go]); A=W[:3,:3]
    P=m['pos']@A.T+W[:3,3]
    Nm=m['nrm']@np.linalg.inv(A)   # normal en mundo (inversa transpuesta)
    T=m['tris']
    a,bb,c=P[T[:,0]],P[T[:,1]],P[T[:,2]]
    cr=np.cross(bb-a,c-a); ln=np.linalg.norm(cr,axis=1); ok=ln>1e-9
    cr[ok]/=ln[ok,None]
    avg=Nm[T[:,0]]+Nm[T[:,1]]+Nm[T[:,2]]
    sgn=np.sign((cr*avg).sum(1)); sgn[sgn==0]=1
    nrm=cr*sgn[:,None]
    tris_w.append((np.stack([a,bb,c],1)[ok],nrm[ok]))

# --- BoxColliders solidos: SOLO las placas/rampas finas (p.ej. 'StairFlat') van a la rejilla estatica.
# Los bloqueos (upstairBlocker, Cube junto a la puerta, Blocker*...) pueden activarse/desactivarse con la
# historia, asi que NO se hornean aqui: quedan como cajas solidas en levelN_colliders.h.
BOXF=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
nbox=0; incl=[]
for o in d['objs']:
    if o[3]!=65: continue
    go=struct.unpack_from('<ii',b,o[1])[1]
    if not active.get(go,1) or b[o[1]+16] or go not in go2tr: continue
    size=np.array(struct.unpack_from('<3f',b,o[1]+20)); cen=np.array(struct.unpack_from('<3f',b,o[1]+32))
    W=world(go2tr[go]); sc=np.sqrt((W[:3,:3]**2).sum(0)); R=W[:3,:3]/sc[None,:]
    dims=size*sc; thin=int(np.argmin(dims))
    if dims[thin]>0.5 or abs(R[1,thin])<0.3: skipped['caja-bloqueo (dinamica)']+=1; continue
    half=size/2
    corners=np.array([[sx,sy,sz] for sx in(-1,1) for sy in(-1,1) for sz in(-1,1)])*half+cen
    Pw=(np.hstack([corners,np.ones((8,1))])@W.T)[:,:3]; ctr=Pw.mean(0)
    T=[];N_=[]
    for q in BOXF:
        for tri in ((q[0],q[1],q[2]),(q[0],q[2],q[3])):
            a_,b_,c_=Pw[list(tri)]; n_=np.cross(b_-a_,c_-a_); ln=np.linalg.norm(n_)
            if ln<1e-9: continue
            n_/=ln
            if np.dot(n_,(a_+b_+c_)/3-ctr)<0: n_=-n_
            T.append(np.stack([a_,b_,c_])); N_.append(n_)
    if T: tris_w.append((np.array(T),np.array(N_))); nbox+=1; incl.append((gos[go]['name'],np.round(ctr,1).tolist(),np.round(dims,2).tolist(),round(float(R[1,thin]),2)))
print('placas/rampas incluidas en la rejilla:',incl)

TRI=np.concatenate([t[0] for t in tris_w]); NRM=np.concatenate([t[1] for t in tris_w])
print('triángulos de colisión:',len(TRI),'omitidos:',dict(skipped))
CROP=os.environ.get('PZ_CROP')   # "x0,x1,z0,z1": solo esa zona (p.ej. la casa); el resto lo cubrira el terreno
if CROP:
    cx0,cx1,cz0,cz1=map(float,CROP.split(','))
    bx=TRI[:,:,0]; bz=TRI[:,:,2]
    keep=(bx.max(1)>=cx0)&(bx.min(1)<=cx1)&(bz.max(1)>=cz0)&(bz.min(1)<=cz1)
    TRI,NRM=TRI[keep],NRM[keep]
    print('recorte',CROP,'-> triángulos:',len(TRI))
    ox,oz=np.floor(cx0/CS)*CS,np.floor(cz0/CS)*CS
    nx=int(np.ceil((cx1-ox)/CS)); nz=int(np.ceil((cz1-oz)/CS))
else:
    mn=TRI.reshape(-1,3).min(0); mx=TRI.reshape(-1,3).max(0)
    ox,oz=np.floor(mn[0]/CS)*CS,np.floor(mn[2]/CS)*CS
    nx=int(np.ceil((mx[0]-ox)/CS))+1; nz=int(np.ceil((mx[2]-oz)/CS))+1
print('rejilla',nx,'x',nz,'=',nx*nz,'celdas; origen',ox,oz)
floors=[];ceils=[];walls=[]
for P,n in zip(TRI,NRM):
    xs,zs=P[:,0],P[:,2]
    i0=max(0,int(np.floor((xs.min()-ox)/CS))); i1=min(nx-1,int(np.floor((xs.max()-ox)/CS)))
    j0=max(0,int(np.floor((zs.min()-oz)/CS))); j1=min(nz-1,int(np.floor((zs.max()-oz)/CS)))
    pts=P[:,[0,2]]
    area2=(P[1,0]-P[0,0])*(P[2,2]-P[0,2])-(P[2,0]-P[0,0])*(P[1,2]-P[0,2])
    elen=max(np.linalg.norm(pts[1]-pts[0]),np.linalg.norm(pts[2]-pts[1]),np.linalg.norm(pts[0]-pts[2]),1e-9)
    if abs(area2)/elen<0.05:
        # triangulo casi vertical: en planta es un segmento -> muestrear a lo largo del segmento mas largo
        pr=[(0,1),(1,2),(2,0)]; k=max(pr,key=lambda e:np.linalg.norm(pts[e[0]]-pts[e[1]]))
        A,B=pts[k[0]],pts[k[1]]; m=max(2,int(np.linalg.norm(B-A)/(CS*0.25))+2)
        tt=np.linspace(0,1,m)[:,None]; sp=A*(1-tt)+B*tt
        ci=np.floor((sp[:,0]-ox)/CS).astype(int); cj=np.floor((sp[:,1]-oz)/CS).astype(int)
        key=np.unique(cj*nx+ci); ii=key%nx; jj=key//nx
        keep_=(ii>=0)&(ii<nx)&(jj>=0)&(jj<nz); ii,jj=ii[keep_],jj[keep_]
        cx=ox+ii*CS; cz=oz+jj*CS; ok=np.ones(len(ii),bool); thin_=True
    else:
        ii,jj=np.meshgrid(np.arange(i0,i1+1),np.arange(j0,j1+1)); ii=ii.ravel(); jj=jj.ravel()
        cx=ox+ii*CS; cz=oz+jj*CS; ok=np.ones(len(ii),bool); thin_=False
        if i1>i0 or j1>j0:
            for e in range(3):
                a=P[e,[0,2]]; bq=P[(e+1)%3,[0,2]]; c_=P[(e+2)%3,[0,2]]
                ex,ez=bq-a; nxx,nzz=ez,-ex
                if nxx*(c_[0]-a[0])+nzz*(c_[1]-a[1])>0: nxx,nzz=-nxx,-nzz
                px=cx+(0 if nxx>0 else CS); pz=cz+(0 if nzz>0 else CS)
                ok&=~((nxx*(px-a[0])+nzz*(pz-a[1]))>0)
    ok&=(ii>=0)&(ii<nx)&(jj>=0)&(jj<nz)
    cell=(jj*nx+ii)[ok]
    if len(cell)==0: continue
    ymin,ymax=P[:,1].min(),P[:,1].max()
    if n[1]>0.7 or n[1]<-0.7:
        # altura del plano en el centro de cada celda
        y=P[0,1]-(n[0]*(cx[ok]+CS/2-P[0,0])+n[2]*(cz[ok]+CS/2-P[0,2]))/n[1]
        y=np.clip(y,ymin,ymax).astype(np.float32)
        (floors if n[1]>0 else ceils).append((cell.astype(np.int64),y))
    else:
        if thin_ or abs(n[1])<1e-3:
            lo=np.full(len(cell),ymin,np.float32); hi=np.full(len(cell),ymax,np.float32)
        else:   # plano inclinado (p.ej. techo empinado): rango de altura REAL sobre cada celda, no el del triangulo entero
            xc,zc=cx[ok],cz[ok]
            ys=np.array([P[0,1]-(n[0]*(xc+ddx-P[0,0])+n[2]*(zc+ddz-P[0,2]))/n[1] for ddx,ddz in ((0,0),(CS,0),(0,CS),(CS,CS))])
            lo=np.clip(ys.min(0),ymin,ymax).astype(np.float32); hi=np.clip(ys.max(0),ymin,ymax).astype(np.float32)
        walls.append((cell.astype(np.int64),lo,hi))

# --- el terreno de Unity (camino/jardin) es un piso mas: una muestra por celda a la altura del terreno
from terrain import load_terrain
_t=load_terrain(U,LV)
if _t is not None:
    TH=_t['H']+_t['base_y']; tres=TH.shape[0]
    jj_,ii_=np.meshgrid(np.arange(nz),np.arange(nx),indexing='ij')
    wx=ox+(ii_.ravel()+0.5)*CS; wz=oz+(jj_.ravel()+0.5)*CS
    u=(wx-_t['x0'])/(_t['dx']*(tres-1))*(tres-1); v=(wz-_t['z0'])/(_t['dz']*(tres-1))*(tres-1)
    inside=(u>=0)&(u<=tres-1)&(v>=0)&(v<=tres-1)
    u0=np.clip(np.floor(u).astype(int),0,tres-2); v0=np.clip(np.floor(v).astype(int),0,tres-2); fu=u-u0; fv=v-v0
    hh=(TH[v0,u0]*(1-fu)*(1-fv)+TH[v0,u0+1]*fu*(1-fv)+TH[v0+1,u0]*(1-fu)*fv+TH[v0+1,u0+1]*fu*fv)
    cells_t=(jj_.ravel()*nx+ii_.ravel())[inside]
    floors.append((cells_t.astype(np.int64),hh[inside].astype(np.float32)))
    print('terreno agregado como piso en',int(inside.sum()),'celdas (altura %.2f..%.2f)'%(hh[inside].min(),hh[inside].max()))
def cat(l,k): return np.concatenate([x[k] for x in l])
fc,fy=cat(floors,0),cat(floors,1); cc,cy=cat(ceils,0),cat(ceils,1)
wcl,wlo,whi=cat(walls,0),cat(walls,1),cat(walls,2)
print('muestras: suelos',len(fc),'techos',len(cc),'paredes',len(wcl))
N=nx*nz
# --- pisos: ordenar por (celda,y), agrupar a menos de 0.25 m, quedarse el mas alto del grupo
o=np.lexsort((fy,fc)); fc,fy=fc[o],fy[o]
new=np.ones(len(fc),bool); new[1:]=(fc[1:]!=fc[:-1])|((fy[1:]-fy[:-1])>0.25)
gid=np.cumsum(new)-1; gc=fc[new]; gy=np.maximum.reduceat(fy,np.flatnonzero(new))
layer=np.zeros(len(gc),np.int64); 
first=np.ones(len(gc),bool); first[1:]=gc[1:]!=gc[:-1]
start=np.flatnonzero(first); rank=np.arange(len(gc))-np.repeat(start,np.diff(np.append(start,len(gc))))
keep=rank<NL
H=np.full((N,NL),np.nan,np.float32); H[gc[keep],rank[keep]]=gy[keep]
# --- techos
o=np.lexsort((cy,cc)); cc,cy=cc[o],cy[o]
ckey=cc.astype(np.float64)*4096+(cy+1000.0)
blocked=np.zeros((N,NL),bool); blk_ceil=np.zeros((N,NL),bool); blk_wall=np.zeros((N,NL),bool)
for L in range(NL):
    f=H[:,L]; has=~np.isnan(f); idx=np.flatnonzero(has)
    q=idx.astype(np.float64)*4096+(f[idx]+0.2+1000.0)
    pos=np.searchsorted(ckey,q)
    pos_c=np.minimum(pos,len(cc)-1)
    same=(pos<len(cc))&(cc[pos_c]==idx)
    clear=np.where(same,cy[pos_c]-f[idx],1e9)
    blocked[idx[clear<HEIGHT-0.15],L]=True; blk_ceil[idx[clear<HEIGHT-0.15],L]=True
# --- paredes a la altura del cuerpo
for L in range(NL):
    f=H[wcl,L]; ok=~np.isnan(f)&(whi>f+STEP+0.05)&(wlo<f+HEIGHT-0.1)
    blocked[wcl[ok],L]=True; blk_wall[wcl[ok],L]=True
# --- depuracion opcional: PZ_DEBUG_CELL="x,z" muestra todas las superficies de esa celda
if os.environ.get('PZ_DEBUG_CELL'):
    dx_,dz_=map(float,os.environ['PZ_DEBUG_CELL'].split(',')); dc=int((dz_-oz)/CS)*nx+int((dx_-ox)/CS)
    print('DEBUG celda',dc,'pisos',np.round(H[dc],2),'bloqueo techo',blk_ceil[dc],'pared',blk_wall[dc])
    print('  techos (y):',np.round(np.sort(cy[cc==dc]),2)[:20])
    m=wcl==dc; print('  paredes (ymin..ymax):',[(round(float(a),2),round(float(b),2)) for a,b in zip(wlo[m],whi[m])][:12])
# --- exportar
os.makedirs(OUT,exist_ok=True)
hq=np.where(np.isnan(H),0x7FFF,np.round(H*32)).astype('<i2')
fl=(blocked[:,0]*1+blocked[:,1]*2+blocked[:,2]*4).astype(np.uint8)
rec=np.zeros(N,dtype=[('h','<i2',(3,)),('f','u1'),('p','u1')]); rec['h']=hq; rec['f']=fl
blob=struct.pack('<4sfffiii',b'PZG1',CS,ox,oz,nx,nz,NL)+rec.tobytes()
open(os.path.join(OUT,LV+'_grid.bin'),'wb').write(blob)
walk=(~np.isnan(H))&(~blocked)
print('celdas con piso 0:',int((~np.isnan(H[:,0])).sum()),'transitables piso0:',int(walk[:,0].sum()),'piso1:',int(walk[:,1].sum()),'piso2:',int(walk[:,2].sum()),'| bytes',len(blob))
np.save(os.path.join('/tmp',LV+'_grid_dbg.npy'),np.stack([H[:,0],H[:,1],blocked[:,0],blocked[:,1]]))
np.savez('/tmp/'+LV+'_why.npz',H=H,c=blk_ceil,w=blk_wall)
open('/tmp/'+LV+'_grid_meta.txt','w').write(f'{CS} {ox} {oz} {nx} {nz}')
