import struct,sys
# ---------- minimal .NET metadata reader + IL disassembler ----------
CODED={
 'TypeDefOrRef':(2,[2,1,27]),'HasConstant':(2,[4,8,23]),
 'HasCustomAttribute':(5,[6,4,1,2,8,9,10,0,14,23,20,17,26,27,32,35,38,39,40,42,44,43]),
 'HasFieldMarshal':(1,[4,8]),'HasDeclSecurity':(2,[2,6,32]),'MemberRefParent':(3,[2,1,26,6,27]),
 'HasSemantics':(1,[20,23]),'MethodDefOrRef':(1,[6,10]),'MemberForwarded':(1,[4,6]),
 'Implementation':(2,[38,35,39]),'CustomAttributeType':(3,[None,None,6,10,None]),
 'ResolutionScope':(2,[0,26,35,1]),'TypeOrMethodDef':(1,[2,6])}
# column kinds: number=fixed bytes, 'S','G','B' heaps, ('T',n)=table idx, ('C',name)=coded
SCHEMA={
0:[2,'S','G','G','G'],1:[('C','ResolutionScope'),'S','S'],2:[4,'S','S',('C','TypeDefOrRef'),('T',4),('T',6)],
3:[('T',4)],4:[2,'S','B'],5:[('T',6)],6:[4,2,2,'S','B',('T',8)],7:[('T',8)],8:[2,2,'S'],
9:[('T',2),('C','TypeDefOrRef')],10:[('C','MemberRefParent'),'S','B'],11:[2,('C','HasConstant'),'B'],
12:[('C','HasCustomAttribute'),('C','CustomAttributeType'),'B'],13:[('C','HasFieldMarshal'),'B'],
14:[2,('C','HasDeclSecurity'),'B'],15:[2,4,('T',2)],16:[4,('T',4)],17:['B'],18:[('T',2),('T',20)],19:[('T',20)],
20:[2,'S',('C','TypeDefOrRef')],21:[('T',2),('T',23)],22:[('T',23)],23:[2,'S','B'],
24:[2,('T',6),('C','HasSemantics')],25:[('T',2),('C','MethodDefOrRef'),('C','MethodDefOrRef')],26:['S'],27:['B'],
28:[2,('C','MemberForwarded'),'S',('T',26)],29:[4,('T',4)],30:[4,4],31:[4],
32:[4,2,2,2,2,4,'B','S','S'],33:[4],34:[4,4,4],35:[2,2,2,2,4,'B','S','S','B'],36:[4,('T',35)],37:[4,4,4,('T',35)],
38:[4,'S','B'],39:[4,4,'S','S',('C','Implementation')],40:[4,4,'S',('C','Implementation')],41:[('T',2),('T',2)],
42:[2,2,('C','TypeOrMethodDef'),'S'],43:[('C','MethodDefOrRef'),'B'],44:[('T',42),('C','TypeDefOrRef')]}
OP1={0:'nop',1:'break',2:'ldarg.0',3:'ldarg.1',4:'ldarg.2',5:'ldarg.3',6:'ldloc.0',7:'ldloc.1',8:'ldloc.2',9:'ldloc.3',10:'stloc.0',11:'stloc.1',12:'stloc.2',13:'stloc.3',
0x14:'ldnull',0x15:'ldc.i4.m1',0x25:'dup',0x26:'pop',0x2A:'ret',0x7A:'throw',0x8E:'ldlen',0xDC:'endfinally',0xC3:'ckfinite'}
for i in range(9): OP1[0x16+i]='ldc.i4.%d'%i
for c,n in [(0x46,'ldind.i1'),(0x47,'ldind.u1'),(0x48,'ldind.i2'),(0x49,'ldind.u2'),(0x4A,'ldind.i4'),(0x4B,'ldind.u4'),(0x4C,'ldind.i8'),(0x4D,'ldind.i'),(0x4E,'ldind.r4'),(0x4F,'ldind.r8'),(0x50,'ldind.ref'),(0x51,'stind.ref'),(0x52,'stind.i1'),(0x53,'stind.i2'),(0x54,'stind.i4'),(0x55,'stind.i8'),(0x56,'stind.r4'),(0x57,'stind.r8'),
 (0x58,'add'),(0x59,'sub'),(0x5A,'mul'),(0x5B,'div'),(0x5C,'div.un'),(0x5D,'rem'),(0x5E,'rem.un'),(0x5F,'and'),(0x60,'or'),(0x61,'xor'),(0x62,'shl'),(0x63,'shr'),(0x64,'shr.un'),(0x65,'neg'),(0x66,'not'),
 (0x67,'conv.i1'),(0x68,'conv.i2'),(0x69,'conv.i4'),(0x6A,'conv.i8'),(0x6B,'conv.r4'),(0x6C,'conv.r8'),(0x6D,'conv.u4'),(0x6E,'conv.u8'),(0x76,'conv.r.un'),
 (0x90,'ldelem.i1'),(0x91,'ldelem.u1'),(0x92,'ldelem.i2'),(0x93,'ldelem.u2'),(0x94,'ldelem.i4'),(0x95,'ldelem.u4'),(0x96,'ldelem.i8'),(0x97,'ldelem.i'),(0x98,'ldelem.r4'),(0x99,'ldelem.r8'),(0x9A,'ldelem.ref'),
 (0x9B,'stelem.i'),(0x9C,'stelem.i1'),(0x9D,'stelem.i2'),(0x9E,'stelem.i4'),(0x9F,'stelem.i8'),(0xA0,'stelem.r4'),(0xA1,'stelem.r8'),(0xA2,'stelem.ref'),
 (0xD1,'conv.u2'),(0xD2,'conv.u1'),(0xD3,'conv.i'),(0xD6,'add.ovf'),(0xD7,'add.ovf.un'),(0xD8,'mul.ovf'),(0xD9,'mul.ovf.un'),(0xDA,'sub.ovf'),(0xDB,'sub.ovf.un'),(0xE0,'conv.u')]: OP1[c]=n
OPS={0x0E:('ldarg.s','u1'),0x0F:('ldarga.s','u1'),0x10:('starg.s','u1'),0x11:('ldloc.s','u1'),0x12:('ldloca.s','u1'),0x13:('stloc.s','u1'),
0x1F:('ldc.i4.s','i1'),0x20:('ldc.i4','i4'),0x21:('ldc.i8','i8'),0x22:('ldc.r4','f4'),0x23:('ldc.r8','f8'),
0x27:('jmp','tok'),0x28:('call','tok'),0x29:('calli','tok'),0x6F:('callvirt','tok'),0x70:('cpobj','tok'),0x71:('ldobj','tok'),0x72:('ldstr','str'),0x73:('newobj','tok'),0x74:('castclass','tok'),0x75:('isinst','tok'),
0x79:('unbox','tok'),0x7B:('ldfld','tok'),0x7C:('ldflda','tok'),0x7D:('stfld','tok'),0x7E:('ldsfld','tok'),0x7F:('ldsflda','tok'),0x80:('stsfld','tok'),0x81:('stobj','tok'),
0x8C:('box','tok'),0x8D:('newarr','tok'),0x8F:('ldelema','tok'),0xA3:('ldelem','tok'),0xA4:('stelem','tok'),0xA5:('unbox.any','tok'),0xD0:('ldtoken','tok'),0xDD:('leave','br4'),0xDE:('leave.s','br1'),
0x2B:('br.s','br1'),0x2C:('brfalse.s','br1'),0x2D:('brtrue.s','br1'),0x2E:('beq.s','br1'),0x2F:('bge.s','br1'),0x30:('bgt.s','br1'),0x31:('ble.s','br1'),0x32:('blt.s','br1'),0x33:('bne.un.s','br1'),0x34:('bge.un.s','br1'),0x35:('bgt.un.s','br1'),0x36:('ble.un.s','br1'),0x37:('blt.un.s','br1'),
0x38:('br','br4'),0x39:('brfalse','br4'),0x3A:('brtrue','br4'),0x3B:('beq','br4'),0x3C:('bge','br4'),0x3D:('bgt','br4'),0x3E:('ble','br4'),0x3F:('blt','br4'),0x40:('bne.un','br4'),0x41:('bge.un','br4'),0x42:('bgt.un','br4'),0x43:('ble.un','br4'),0x44:('blt.un','br4'),
0x45:('switch','sw')}
OP2={0x01:'ceq',0x02:'cgt',0x03:'cgt.un',0x04:'clt',0x05:'clt.un',0x0F:'localloc',0x1A:'rethrow'}
OP2T={0x06:'ldftn',0x07:'ldvirtftn',0x15:'initobj',0x16:'constrained.',0x1C:'sizeof'}
OP2A={0x09:'ldarg',0x0A:'ldarga',0x0B:'starg',0x0C:'ldloc',0x0D:'ldloca',0x0E:'stloc'}
class Asm:
    def __init__(s,path):
        d=open(path,'rb').read(); s.d=d
        pe=struct.unpack_from('<I',d,0x3c)[0]
        nsec=struct.unpack_from('<H',d,pe+6)[0]; osz=struct.unpack_from('<H',d,pe+20)[0]
        opt=pe+24; magic=struct.unpack_from('<H',d,opt)[0]
        dd=opt+(96 if magic==0x10b else 112)
        clirva=struct.unpack_from('<I',d,dd+14*8)[0]
        s.secs=[]
        sp=opt+osz
        for i in range(nsec):
            vs,va,rs,rp=struct.unpack_from('<IIII',d,sp+8+i*40); s.secs.append((va,vs,rp,rs))
        cli=s.rva2off(clirva)
        mdrva=struct.unpack_from('<I',d,cli+8)[0]
        md=s.rva2off(mdrva); s.md=md
        vl=struct.unpack_from('<I',d,md+12)[0]
        p=md+16+vl; p+=2; ns=struct.unpack_from('<H',d,p)[0]; p+=2
        st={}
        for i in range(ns):
            off,sz=struct.unpack_from('<II',d,p); p+=8
            e=d.index(b'\0',p); nm=d[p:e].decode(); p=(e+1+3)&~3
            st[nm]=(md+off,sz)
        s.st=st
        s.strh=st['#Strings'][0]; s.us=st['#US'][0]; s.blob=st['#Blob'][0]
        t,_=st['#~']
        hs=d[t+6]; s.hs=hs
        valid=struct.unpack_from('<Q',d,t+8)[0]
        p=t+24; rows={}
        for i in range(64):
            if valid>>i&1: rows[i]=struct.unpack_from('<I',d,p)[0]; p+=4
        s.rows=rows
        def hsz(bit): return 4 if hs&bit else 2
        s.ssz,s.gsz,s.bsz=hsz(1),hsz(2),hsz(4)
        def idx(tb): return 4 if rows.get(tb,0)>=65536 else 2
        def cidx(n):
            bits,tbls=CODED[n]
            mx=max(rows.get(x,0) for x in tbls if x is not None)
            return 4 if mx>=(1<<(16-bits)) else 2
        s.tabs={}
        for tb in sorted(rows):
            cols=[]
            for c in SCHEMA[tb]:
                if isinstance(c,int): cols.append(c)
                elif c=='S': cols.append(s.ssz)
                elif c=='G': cols.append(s.gsz)
                elif c=='B': cols.append(s.bsz)
                elif c[0]=='T': cols.append(idx(c[1]))
                else: cols.append(cidx(c[1]))
            rs=sum(cols); data=[]
            for r in range(rows[tb]):
                row=[]
                for w in cols:
                    row.append(int.from_bytes(d[p:p+w],'little')); p+=w
                data.append(row)
            s.tabs[tb]=data
    def rva2off(s,rva):
        for va,vs,rp,rs in s.secs:
            if va<=rva<va+max(vs,rs): return rva-va+rp
        raise ValueError(hex(rva))
    def S(s,i):
        if i==0: return ''
        p=s.strh+i; e=s.d.index(b'\0',p); return s.d[p:e].decode('utf8','replace')
    def US(s,i):
        p=s.us+i; n=s.d[p]
        if n&0x80==0: ln=n; p+=1
        elif n&0xC0==0x80: ln=((n&0x3f)<<8)|s.d[p+1]; p+=2
        else: ln=((n&0x1f)<<24)|(s.d[p+1]<<16)|(s.d[p+2]<<8)|s.d[p+3]; p+=4
        return s.d[p:p+ln-1].decode('utf-16le','replace')
    def tname(s,tb,i):
        # i is 1-based row
        if tb==2: r=s.tabs[2][i-1]; return (s.S(r[2])+'.' if s.S(r[2]) else '')+s.S(r[1])
        if tb==1: r=s.tabs[1][i-1]; return (s.S(r[2])+'.' if s.S(r[2]) else '')+s.S(r[1])
        if tb==27: return '<typespec>'
        return '?'
    def decode_coded(s,name,v):
        bits,tbls=CODED[name]; tag=v&((1<<bits)-1); return tbls[tag],(v>>bits)
    def method_owner(s,mi):
        # mi 1-based methoddef -> typedef idx
        td=s.tabs[2]
        for i in range(len(td)):
            start=td[i][5]; end=td[i+1][5] if i+1<len(td) else len(s.tabs[6])+1
            if start<=mi<end: return i+1
    def field_owner(s,fi):
        td=s.tabs[2]
        for i in range(len(td)):
            start=td[i][4]; end=td[i+1][4] if i+1<len(td) else len(s.tabs[4])+1
            if start<=fi<end: return i+1
    def tok(s,t):
        tb=t>>24; r=t&0xFFFFFF
        try:
            if tb==0x0A:
                row=s.tabs[10][r-1]; k,ix=s.decode_coded('MemberRefParent',row[0])
                return s.tname(k,ix)+'::'+s.S(row[1])
            if tb==0x06:
                return s.tname(2,s.method_owner(r))+'::'+s.S(s.tabs[6][r-1][3])
            if tb==0x04:
                return s.tname(2,s.field_owner(r))+'::'+s.S(s.tabs[4][r-1][1])
            if tb==0x01: return s.tname(1,r)
            if tb==0x02: return s.tname(2,r)
            if tb==0x1B: return '<typespec>'
            if tb==0x2B:
                row=s.tabs[43][r-1]; k,ix=s.decode_coded('MethodDefOrRef',row[0])
                return s.tok((0x06 if k==6 else 0x0A)<<24|ix)+'<..>'
        except Exception as e: pass
        return '0x%08x'%t
    def body(s,mi):
        row=s.tabs[6][mi-1]; rva=row[0]
        if rva==0: return None
        o=s.rva2off(rva); b=s.d[o]
        if b&3==2: sz=b>>2; return s.d[o+1:o+1+sz]
        flags,ms,cs,loc=struct.unpack_from('<HHII',s.d,o)
        hdr=(flags>>12)*4
        return s.d[o+hdr:o+hdr+cs]
    def disasm(s,code):
        out=[];p=0;n=len(code)
        while p<n:
            at=p;op=code[p];p+=1
            if op==0xFE:
                o2=code[p];p+=1
                if o2 in OP2: out.append((at,OP2[o2],'')); continue
                if o2 in OP2T: t=struct.unpack_from('<I',code,p)[0];p+=4; out.append((at,OP2T[o2],s.tok(t))); continue
                if o2 in OP2A: v=struct.unpack_from('<H',code,p)[0];p+=2; out.append((at,OP2A[o2],str(v))); continue
                if o2 in (0x12,): p+=1; out.append((at,'unaligned.','')); continue
                out.append((at,'fe%02x'%o2,'')); continue
            if op in OPS:
                nm,kind=OPS[op]
                if kind=='u1': a=str(code[p]);p+=1
                elif kind=='i1': a=str(struct.unpack_from('<b',code,p)[0]);p+=1
                elif kind=='i4': a=str(struct.unpack_from('<i',code,p)[0]);p+=4
                elif kind=='i8': a=str(struct.unpack_from('<q',code,p)[0]);p+=8
                elif kind=='f4': a='%g'%struct.unpack_from('<f',code,p)[0];p+=4
                elif kind=='f8': a='%g'%struct.unpack_from('<d',code,p)[0];p+=8
                elif kind=='tok': a=s.tok(struct.unpack_from('<I',code,p)[0]);p+=4
                elif kind=='str':
                    t=struct.unpack_from('<I',code,p)[0];p+=4
                    a=repr(s.US(t&0xFFFFFF))
                elif kind=='br1': r=struct.unpack_from('<b',code,p)[0];p+=1;a='IL_%04x'%(p+r)
                elif kind=='br4': r=struct.unpack_from('<i',code,p)[0];p+=4;a='IL_%04x'%(p+r)
                elif kind=='sw':
                    cnt=struct.unpack_from('<I',code,p)[0];p+=4
                    base=p+4*cnt; tg=struct.unpack_from('<%di'%cnt,code,p);p+=4*cnt
                    a=','.join('IL_%04x'%(base+x) for x in tg)
                out.append((at,nm,a)); continue
            out.append((at,OP1.get(op,'op%02x'%op),''))
        return out
    def dump(s):
        L=[]
        tds=s.tabs[2]; mds=s.tabs[6]; fds=s.tabs[4]
        for i,td in enumerate(tds):
            nm=s.tname(2,i+1)
            ext=''
            if td[3]:
                k,ix=s.decode_coded('TypeDefOrRef',td[3]); ext=' : '+s.tname(k,ix)
            L.append('\n=== class %s%s'%(nm,ext))
            fs=td[4]; fe=tds[i+1][4] if i+1<len(tds) else len(fds)+1
            for f in range(fs,fe): L.append('  field %s'%s.S(fds[f-1][1]))
            ms=td[5]; me=tds[i+1][5] if i+1<len(tds) else len(mds)+1
            for m in range(ms,me):
                L.append('  method %s'%s.S(mds[m-1][3]))
                c=s.body(m)
                if c:
                    for at,nm2,a in s.disasm(c): L.append('    IL_%04x: %s %s'%(at,nm2,a))
        return '\n'.join(L)
if __name__=='__main__':
    a=Asm(sys.argv[1]); print(a.dump())
