#!/usr/bin/env python3
"""Convierte una escena de Unity 3.5 (level1, level2...) a un blob binario para PS2.
Uso: python convert_scene.py <uploads_dir> <level> <out_dir>
Formato PZW1 (little endian):
  header: magic 'PZW1', nTex, nBatch, nVerts, nIdx, posScale(float)
  tex[nTex]: w(u16) h(u16) dataOffset(u32)  -> datos: 1024B paleta RGBA + w*h indices (CLUT8)
  batch[nBatch] (24B): texId(i16, -1=sin textura) pad(u16) firstVert vertCount firstIdx idxCount (u32) colorRGBA(u32: R|G<<8|B<<16|0x80<<24, formato GS)
  verts: x,y,z (i16, * posScale = metros), u,v (i16, 8.8 fijo)
  idx: u16 (triangle list, relativos a firstVert)
"""
import sys,struct,os,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from unity9 import parse
from meshdec import decode_mesh, rstr
from texdec import decode_texture
U,LEVEL,OUT=sys.argv[1].rstrip('/')+'/',sys.argv[2],sys.argv[3]
MAXTEX=int(os.environ.get('MAXTEX','128'))
files={}
def F(n):
    if n not in files: files[n]=parse(U+n)
    return files[n]
def resolve(fname,fid,pid):
    if pid==0: return None
    if fid==0: return (fname,pid)
    ext=F(fname)['ext'][fid-1]
    if not ext.endswith('.assets') and ext not in ('mainData',) and not ext.startswith('level'): return None
    return (ext,pid)
def objs_by_class(fname,cls): return [o for o in F(fname)['objs'] if o[3]==cls]
def find(fname,pid):
    for o in F(fname)['objs']:
        if o[0]==pid: return o
# ---- materials -> main texture
def material_info(key):
    """devuelve (texkey|None, (r,g,b)) ; color por defecto gris claro si es material por defecto de Unity"""
    if key is None: return None,(200,200,200)
    fname,pid=key; d=F(fname); o=find(fname,pid)
    if o is None or o[3]!=21: return None,(200,200,200)
    b=d['b']; p=o[1]; n,p=rstr(b,p); p+=8
    nt=struct.unpack_from('<I',b,p)[0]; p+=4; tex=None
    for i in range(nt):
        nm,p=rstr(b,p); fid,tp=struct.unpack_from('<ii',b,p); p+=8+16
        if nm=='_MainTex': tex=resolve(fname,fid,tp)
    nf=struct.unpack_from('<I',b,p)[0]; p+=4
    for i in range(nf):
        nm,p=rstr(b,p); p+=4
    nc=struct.unpack_from('<I',b,p)[0]; p+=4; col=(255,255,255)
    for i in range(nc):
        nm,p=rstr(b,p); c=struct.unpack_from('<4f',b,p); p+=16
        if nm=='_Color': col=tuple(int(max(0,min(1,x))*255) for x in c[:3])
    return tex,col
tex_cache={}
def tex_info(key):
    if key is None: return None
    if key in tex_cache: return tex_cache[key]
    fname,pid=key; o=find(fname,pid)
    if o is None or o[3]!=28: tex_cache[key]=None; return None
    name,img,fmt=decode_texture(F(fname)['b'],o[1],o[2])
    if img is None: tex_cache[key]=None; return None
    w,h=img.size; s=max(1,max(w,h)//MAXTEX)
    nw,nh=max(8,w//s),max(8,h//s)
    small=img.convert('RGB').resize((nw,nh),Image.LANCZOS)
    q=small.quantize(256,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    pal=np.array(q.getpalette()[:768],np.uint8).reshape(-1,3)
    pal=np.vstack([pal,np.zeros((256-len(pal),3),np.uint8)])
    avg=np.array(small).reshape(-1,3).mean(0)
    tex_cache[key]=dict(name=name,w=nw,h=nh,pal=pal,idx=np.array(q,np.uint8),avg=avg)
    return tex_cache[key]
# ---- scene
sc=F(LEVEL); b=sc['b']; ext=sc['ext']
def qmul(a,b_):
    x1,y1,z1,w1=a; x2,y2,z2,w2=b_
    return (w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2, w1*w2-x1*x2-y1*y2-z1*z2)
def qmat(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
trs={}; 
for o in sc['objs']:
    if o[3]==4:
        p=o[1]; go=struct.unpack_from('<ii',b,p); p+=8
        rot=struct.unpack_from('<4f',b,p);p+=16; pos=struct.unpack_from('<3f',b,p);p+=12; scl=struct.unpack_from('<3f',b,p);p+=12
        n=struct.unpack_from('<I',b,p)[0];p+=4+8*n
        fa=struct.unpack_from('<ii',b,p)
        trs[o[0]]=dict(rot=rot,pos=pos,scl=scl,parent=fa[1])
wcache={}
def world(tid):
    if tid in wcache: return wcache[tid]
    t=trs[tid]; M=np.eye(4)
    R=qmat(t['rot'])*np.array(t['scl'])[None,:]
    M[:3,:3]=R; M[:3,3]=t['pos']
    if t['parent'] in trs: M=world(t['parent'])@M
    wcache[tid]=M; return M
gos={}
for o in sc['objs']:
    if o[3]==1:
        p=o[1]; n=struct.unpack_from('<I',b,p)[0]; p+=4
        comps=[struct.unpack_from('<iii',b,p+12*i) for i in range(n)]; p+=12*n+4
        name,p=rstr(b,p); tag=struct.unpack_from('<H',b,p)[0]; act=b[p+2]
        gos[o[0]]=dict(name=name,comps=comps,active=act)
def parent_active(tid):
    while tid in trs:
        # find GO owning this transform: skip (approximation: only own flag)
        break
    return True
mesh_cache={}
def get_mesh(key):
    if key in mesh_cache: return mesh_cache[key]
    fname,pid=key; o=find(fname,pid)
    m=decode_mesh(F(fname)['b'],o[1],o[2]) if o and o[3]==43 else None
    mesh_cache[key]=m; return m
tex_ids={}; tex_list=[]
def tex_id(info_key):
    if info_key is None: return -1
    if info_key in tex_ids: return tex_ids[info_key]
    ti=tex_info(info_key)
    if ti is None: tex_ids[info_key]=-1; return -1
    tex_ids[info_key]=len(tex_list); tex_list.append(ti); return tex_ids[info_key]
verts=[];idxs=[];batches=[]
skipped=dict(inactive=0,skinned=0,nomesh=0)
vbase=0;ibase=0
allpos=[]
for gid,g in gos.items():
    cls={c:(f,p) for c,f,p in g['comps']}
    if 33 not in cls or 23 not in cls or 4 not in cls: continue
    if not g['active']: skipped['inactive']+=1; continue
    mf=find(LEVEL,cls[33][1]); mr=find(LEVEL,cls[23][1])
    mkey=resolve(LEVEL,*struct.unpack_from('<ii',b,mf[1]+8))
    m=get_mesh(mkey) if mkey else None
    if m is None: skipped['nomesh']+=1; continue
    # materials
    p=mr[1]+8+4+16; nm=struct.unpack_from('<I',b,p)[0]; p+=4
    mats=[resolve(LEVEL,*struct.unpack_from('<ii',b,p+8*i)) for i in range(nm)]
    W=world(cls[4][1])
    P=np.hstack([m['pos'],np.ones((m['vc'],1))])@W.T
    P=P[:,:3]; UV=m['uv0'] if 'uv0' in m else np.zeros((m['vc'],2))
    for si,t in enumerate(m['sub_tris']):
        if len(t)==0: continue
        used=np.unique(t); remap=np.zeros(m['vc'],np.int64); remap[used]=np.arange(len(used))
        tk,col=material_info(mats[min(si,len(mats)-1)]) if mats else (None,(200,200,200)); tid=tex_id(tk)
        sv=P[used]; suv=UV[used]
        verts.append((sv,suv)); allpos.append(sv)
        ii=remap[t].reshape(-1).astype(np.uint16)
        idxs.append(ii)
        batches.append((tid,vbase,len(used),ibase,len(ii),col[0]|col[1]<<8|col[2]<<16|0x80<<24))
        vbase+=len(used); ibase+=len(ii)
# ---- terreno de Unity -> baldosas (cada una es un lote: recorte y cribado por distancia funcionan bien)
from terrain import load_terrain
def avg_color_by_name(sub,default):
    for fn in ('sharedassets2.assets','sharedassets3.assets','sharedassets0.assets','sharedassets1.assets'):
        try: dd=F(fn)
        except Exception: continue
        for o in dd['objs']:
            if o[3]==28:
                nm=rstr(dd['b'],o[1])[0]
                if sub in nm.lower():
                    n_,img,_f=decode_texture(dd['b'],o[1],o[2])
                    if img is not None: return tuple(int(x) for x in np.array(img.convert('RGB').resize((16,16))).reshape(-1,3).mean(0))
    return default
TERR=load_terrain(U,LEVEL) if os.environ.get('NOTERRAIN')!='1' else None
terr_info=None
if TERR is not None:
    TH=TERR['H']+TERR['base_y']; res=TH.shape[0]
    tw=TERR['dx']*(res-1); td=TERR['dz']*(res-1)
    flat=(TH.max()-TH.min())<0.01; T=10.0 if flat else 5.0
    ntx=int(round(tw/T)); ntz=int(round(td/T))
    def hs(ix,iz):   # altura en el nodo (ix,iz) de la malla de baldosas (muestreo del mapa de alturas)
        u=min(res-1,max(0,int(round(ix*(res-1)/ntx)))); v=min(res-1,max(0,int(round(iz*(res-1)/ntz)))); return TH[v,u]
    gc=avg_color_by_name('grass',(70,100,50)); cc_=avg_color_by_name('cliff',(95,85,75))
    colg=gc[0]|gc[1]<<8|gc[2]<<16|0x80<<24; colc=cc_[0]|cc_[1]<<8|cc_[2]<<16|0x80<<24
    nt=0
    for iz in range(ntz):
        for ix in range(ntx):
            h00,h10,h01,h11=hs(ix,iz),hs(ix+1,iz),hs(ix,iz+1),hs(ix+1,iz+1)
            x0=TERR['x0']+ix*T; z0=TERR['z0']+iz*T
            P4=np.array([[x0,h00,z0],[x0+T,h10,z0],[x0,h01,z0+T],[x0+T,h11,z0+T]])
            slope=max(abs(h10-h00),abs(h11-h01),abs(h01-h00),abs(h11-h10))/T
            ii=np.array([0,2,3, 0,3,1],np.uint16)
            verts.append((P4,np.zeros((4,2)))); allpos.append(P4); idxs.append(ii)
            batches.append((-1,vbase,4,ibase,6,colc if slope>0.7 else colg)); vbase+=4; ibase+=6; nt+=1
    terr_info=dict(tiles=nt,tile_m=T,flat=bool(flat),grass=gc,cliff=cc_)
    print('terreno:',terr_info)
V=np.vstack([v[0] for v in verts]); UV=np.vstack([v[1] for v in verts])
lo,hi=V.min(0),V.max(0)
scale=max(abs(lo).max(),abs(hi).max())/32000.0
pos16=np.round(V/scale).astype('<i2'); uv16=np.clip(np.round(UV*256),-32768,32767).astype('<i2')
vb=np.hstack([pos16,uv16]).astype('<i2').tobytes()
ib=np.concatenate(idxs).astype('<u2').tobytes()
# textures blob
tb=b''; toff=[]
for t in tex_list:
    toff.append(len(tb)); rgba=np.hstack([t['pal'],np.full((256,1),128,np.uint8)]).tobytes()  # alpha 0x80 = opaco en GS
    tb+=rgba+t['idx'].tobytes()
head=struct.pack('<4sIIIIf',b'PZW1',len(tex_list),len(batches),len(V),len(ib)//2,scale)
tt=b''.join(struct.pack('<HHI',t['w'],t['h'],o) for t,o in zip(tex_list,toff))
bt=b''.join(struct.pack('<hHIIIII',tid,0,fv,vc,fi,ic,cc) for tid,fv,vc,fi,ic,cc in batches)
os.makedirs(OUT,exist_ok=True)
blob=head+tt+bt+vb+ib+tb
open(os.path.join(OUT,LEVEL+'_world.bin'),'wb').write(blob)
tris=len(ib)//6
rep=dict(terrain=terr_info,level=LEVEL,textures=len(tex_list),batches=len(batches),verts=len(V),tris=tris,bytes=len(blob),
         tex_bytes=len(tb),bbox_min=lo.round(2).tolist(),bbox_max=hi.round(2).tolist(),skipped=skipped,MAXTEX=MAXTEX)
json.dump(rep,open(os.path.join(OUT,LEVEL+'_report.json'),'w'),indent=1)
# guardar color medio por textura para previsualizar
np.save(os.path.join(OUT,LEVEL+'_texavg.npy'),np.array([t['avg'] for t in tex_list]))
print(json.dumps(rep,indent=1))
