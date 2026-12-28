import glob,struct,subprocess,os,re,collections,json
from concurrent.futures import ThreadPoolExecutor
T='E:/custom14mods/_tools/TexTools/'; os.makedirs('tmp',exist_ok=True); W=os.path.abspath('tmp')
def go(a):
    i,p=a; d=open(p,'rb').read(); mid=struct.unpack_from('<H',d,10)[0]; _,hk,ft=struct.unpack_from('<III',d,14); x=f'{W}/{i}'
    open(x+'.hkx','wb').write(d[hk:ft]); subprocess.run([T+'NotAssetCc.exe',x+'.hkx',x+'.xml'],cwd=W,capture_output=True)
    if not os.path.exists(x+'.xml'): return p,mid,None
    t=open(x+'.xml',errors='replace').read(); os.remove(x+'.xml'); os.remove(x+'.hkx')
    m=re.search(r'transformTrackToBoneIndices[^>]*>(.*?)</hkparam>',t,re.S); v=[int(k) for k in m.group(1).split()]
    return p,mid,tuple(k for k in v if k>=100)
L=[('TW',p) for p in glob.glob('F:/dpenumbra/Lalafellan Tailsway Animation Pack/**/*.pap',recursive=True)]+[('GT',p) for p in glob.glob('F:/dpenumbra/Graceful Tails - Viera M [[]Core Movements[]]v1.4/**/*.pap',recursive=True)]
with ThreadPoolExecutor(6) as ex: R=list(ex.map(go,enumerate([p for _,p in L])))
c=collections.defaultdict(list)
for (g,_),(p,m,v) in zip(L,R): c[(g,m,v)].append(os.path.basename(p))
for k,v in c.items(): print(k,len(v),v[:6])
