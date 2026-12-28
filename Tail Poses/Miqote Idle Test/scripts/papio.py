import struct,subprocess,os,re
T='E:/custom14mods/_tools/TexTools/'
def split(p):
    d=open(p,'rb').read(); na,mid=struct.unpack_from('<HH',d,8); inf,hk,ft=struct.unpack_from('<III',d,14); return d,na,mid,inf,hk,ft
def toxml(blob,out):
    out=os.path.abspath(out); open(out+'.hkx','wb').write(blob)
    if os.path.exists(out+'.xml'): os.remove(out+'.xml')
    r=subprocess.run([T+'NotAssetCc.exe',out+'.hkx',out+'.xml'],cwd=T,capture_output=True)
    return open(out+'.xml',encoding='utf-8',errors='replace').read()
