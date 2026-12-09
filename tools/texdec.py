import struct, io, sys
sys.path.insert(0,'/home/claude/work')
from PIL import Image
from meshdec import rstr
FMT={1:'A8',5:'ARGB32',10:'DXT1',12:'DXT5',4:'RGBA32',3:'RGB24'}
def dds(w,h,fourcc,data):
    hdr=struct.pack('<4sIIIIIII44sII4s20sI16s',b'DDS ',124,0x1007|0x80000,h,w,len(data),0,0,b'\0'*44,32,4,fourcc,b'\0'*20,0x1000,b'\0'*16)
    return hdr+data
def decode_texture(b,off,size):
    name,p=rstr(b,off)
    w,h,cs,fmt=struct.unpack_from('<iiii',b,p)
    if w<=0 or h<=0: return name,None,fmt
    data=b[off+size-cs:off+size]
    if fmt in (10,12):
        n=(w//4)*(h//4)*(8 if fmt==10 else 16)
        img=Image.open(io.BytesIO(dds(w,h,b'DXT1' if fmt==10 else b'DXT5',data[:n]))).convert('RGBA')
    elif fmt==5: # ARGB32
        import numpy as np
        a=np.frombuffer(data[:w*h*4],np.uint8).reshape(h,w,4)[:,:,[1,2,3,0]]
        img=Image.fromarray(a,'RGBA')
    else: return name,None,fmt
    return name,img.transpose(Image.FLIP_TOP_BOTTOM),fmt
