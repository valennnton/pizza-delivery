import sys,struct; sys.path.insert(0,'/home/claude/work')
from unity9 import parse
from meshdec import rstr
U='/mnt/user-data/uploads/'
sa0=parse(U+'sharedassets0.assets')
script_name={o[0]:rstr(sa0['b'],o[1])[0] for o in sa0['objs'] if o[3]==115}
def load_level(f):
    d=parse(U+f); b=d['b']; ext=d['ext']
    objs={o[0]:o for o in d['objs']}
    gos={}
    for o in d['objs']:
        if o[3]==1:
            p=o[1]; n=struct.unpack_from('<I',b,p)[0]; p+=4
            comps=[]
            for i in range(n):
                cid,fid,pid=struct.unpack_from('<iii',b,p); p+=12; comps.append((cid,fid,pid))
            layer=struct.unpack_from('<I',b,p)[0]; p+=4
            name,p=rstr(b,p)
            gos[o[0]]=dict(name=name,comps=comps,layer=layer)
    # transforms
    tr={}
    for o in d['objs']:
        if o[3]==4:
            p=o[1]
            go=struct.unpack_from('<ii',b,p); p+=8
            rot=struct.unpack_from('<4f',b,p); p+=16
            pos=struct.unpack_from('<3f',b,p); p+=12
            sc=struct.unpack_from('<3f',b,p); p+=12
            nch=struct.unpack_from('<I',b,p)[0]; p+=4
            ch=[struct.unpack_from('<ii',b,p+8*i)[1] for i in range(nch)]; p+=8*nch
            fa=struct.unpack_from('<ii',b,p)
            tr[o[0]]=dict(go=go[1],rot=rot,pos=pos,scale=sc,children=ch,parent=fa[1])
    mb={}
    for o in d['objs']:
        if o[3]==114:
            p=o[1]
            go=struct.unpack_from('<ii',b,p); p+=8
            p+=4
            sf,sp=struct.unpack_from('<ii',b,p)
            nm=script_name.get(sp,'?') if (sf>0 and ext[sf-1]=='sharedassets0.assets') else ('local' if sf==0 else '?')
            mb[o[0]]=dict(go=go[1],script=nm)
    return d,gos,tr,mb
if __name__=='__main__':
    for f in ['level0','level1','level2','level3','level4','mainData']:
        d,gos,tr,mb=load_level(f)
        print('=====',f,'GameObjects',len(gos),'scripts attached',len(mb))
        for m in mb.values():
            g=gos.get(m['go'])
            if g and m['script'] not in ('?',):
                print('  ',repr(g['name']),'->',m['script'])
