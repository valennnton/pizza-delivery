import struct, collections
CLASSES={0:'Object',1:'GameObject',2:'Component',4:'Transform',8:'Behaviour',12:'ParticleAnimator',15:'EllipsoidParticleEmitter',
17:'Pipeline?',20:'Camera',21:'Material',23:'MeshRenderer',25:'Renderer',26:'ParticleRenderer',27:'Texture',28:'Texture2D',29:'Scene',
33:'MeshFilter',41:'OcclusionPortal',43:'Mesh',45:'Skybox',47:'QualitySettings',48:'Shader',49:'TextAsset',50:'Rigidbody2D',54:'Rigidbody',55:'PhysicsManager',
56:'Collider',57:'Joint',58:'CircleCollider2D',59:'HingeJoint',64:'MeshCollider',65:'BoxCollider',74:'AnimationClip',75:'ConstantForce',
81:'AudioListener',82:'AudioSource',83:'AudioClip',84:'RenderTexture',87:'MeshParticleEmitter',88:'ParticleEmitter',89:'Cubemap',
90:'Avatar',95:'Animator',96:'TrailRenderer',104:'RenderSettings',108:'Light',111:'Animation',114:'MonoBehaviour',115:'MonoScript',
116:'MonoManager',117:'Texture3D',120:'LineRenderer',123:'LensFlare',124:'Flare',125:'??',128:'Font',129:'PlayerSettings',134:'PhysicMaterial',
135:'SphereCollider',136:'CapsuleCollider',137:'SkinnedMeshRenderer',138:'FixedJoint',141:'BuildSettings',142:'AssetBundle',
143:'CharacterController',147:'ResourceManager',152:'MovieTexture',153:'ConfigurableJoint',154:'TerrainCollider',156:'TerrainData',
157:'LightmapSettings',158:'WebCamTexture',162:'EditorUserSettings',165:'EditorSettings',170:'?',180:'?',198:'ParticleSystem',199:'ParticleSystemRenderer',
205:'LODGroup',212:'SpriteRenderer',213:'Sprite',218:'?',220:'LightProbeGroup',222:'CanvasRenderer',1001:'Prefab'}
def cn(c): return CLASSES.get(c,'class%d'%c)
class R:
    def __init__(s,b,p=0,e='<'): s.b=b;s.p=p;s.e=e
    def i32(s): v=struct.unpack_from(s.e+'i',s.b,s.p)[0];s.p+=4;return v
    def u32(s): v=struct.unpack_from(s.e+'I',s.b,s.p)[0];s.p+=4;return v
    def i16(s): v=struct.unpack_from(s.e+'h',s.b,s.p)[0];s.p+=2;return v
    def cstr(s):
        e=s.b.index(b'\0',s.p); v=s.b[s.p:e].decode('utf8','replace'); s.p=e+1; return v
def skip_tree(r):
    r.cstr(); r.cstr(); r.i32();r.i32();r.i32();r.i32();r.i32()
    n=r.i32()
    for _ in range(n): skip_tree(r)
def parse(path):
    b=open(path,'rb').read()
    ms,fs,ver,off=struct.unpack('>IIII',b[:16])
    r=R(b,20)
    uver=r.cstr()
    plat=r.i32()
    nt=r.i32(); assert nt==0, nt
    r.i32()
    nobj=r.i32()
    objs=[]
    for _ in range(nobj):
        pid=r.i32(); bs=r.i32(); sz=r.i32(); tid=r.i32(); cid=r.i32()
        objs.append((pid,bs+off,sz,cid))
    nx=r.i32(); ext=[]
    for _ in range(nx):
        r.cstr(); r.p+=16; r.i32(); ext.append(r.cstr())
    return dict(b=b,off=off,uver=uver,objs=objs,ext=ext)
if __name__=='__main__':
    import sys
    for f in sys.argv[1:]:
        d=parse(f)
        h=collections.Counter(cn(o[3]) for o in d['objs'])
        print('==',f,d['uver'],len(d['objs']),'objs; externals:',d['ext'])
        print('  ',dict(h.most_common()))
