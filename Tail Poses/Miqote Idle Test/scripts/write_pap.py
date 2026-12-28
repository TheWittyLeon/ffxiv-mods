"""Put the new motion into a copy of the vanilla pap: only the cbnm_id0 spline animation and its timeline length change."""
import sys; sys.path.insert(0,'scripts'); from papio import *; from fk import *; from spline import *; import dec
OUT='miqote_m_idle_tailsway.pap'
def pk(n): # Havok tagfile packed int
    v=abs(n)<<1|(n<0); o=bytearray()
    while v>127: o.append(v&127|128); v>>=7
    o.append(v); return bytes(o)
d,na,mid,inf,hk,ft=split('source/c0701_idle.pap'); blob=d[hk:ft]
old,nt,nf,bo,fo,du=dec.anim('#0047'); idx=np.load('work/idx.npy'); mot=np.load('work/from_blender.npy')
N=len(mot); a=mot[:,idx]; new=encode(a); fbo=len(new)   # no float tracks
new+=b'\0'*8   # vanilla keeps 8 spare bytes after the block
i=blob.index(old); f32=lambda x: struct.pack('<f',x)
def rebuild(dur,nf,fbo,cnt): return f32(dur)+pk(nt)+pk(nf)+pk(1)+pk(256)+pk(nt*4)+f32(255/30)+f32(30/255)+f32(1/30)+pk(1)+pk(0)*0
# header layout right before the data: parse it, checking every value against the vanilla XML
def rd(p):
    v=0;s=0
    while True:
        c=blob[p]; v|=(c&127)<<s; s+=7; p+=1
        if not c&128: return (-(v>>1) if v&1 else v>>1),p
durpos=blob.rindex(f32(np.float32(1.8)),0,i); p=durpos+4; vals=[]
for _ in range(5): x,p=rd(p); vals.append(x)
assert vals==[nt,nf,1,256,nt*4],vals
mid1=blob[p:p+12]; p+=12; rest=blob[p:i]; tail_old=pk(fo[0]); 
assert rest.endswith(pk(len(old))) and rest[:-len(pk(len(old)))].endswith(tail_old),rest.hex()
keep=rest[:len(rest)-len(pk(len(old)))-len(tail_old)]
blob2=blob[:durpos]+f32((N-1)/30)+pk(nt)+pk(N)+pk(1)+pk(256)+pk(nt*4)+mid1+keep+pk(fbo)+pk(len(new))+new+blob[i+len(old):]
foot=bytearray(d[ft:]); k=foot.rindex(b'TMDH'); assert struct.unpack_from('<H',foot,k+12)[0]==nf-1; struct.pack_into('<H',foot,k+12,N-1)
k=foot.rindex(b'C009'); assert struct.unpack_from('<i',foot,k+12)[0]==nf-1; struct.pack_into('<i',foot,k+12,N-1)
blob2=blob2.rstrip(b'\0'); blob2+=b'\0'*(-(hk+len(blob2))%16)   # vanilla: footer starts on a 16-byte boundary
head=bytearray(d[:hk]); struct.pack_into('<I',head,22,hk+len(blob2)); 
open(OUT,'wb').write(bytes(head)+blob2+bytes(foot)); print('wrote',OUT,len(head)+len(blob2)+len(foot),'spline bytes',len(new),'old footer offset mod 4',ft%4,'(havok part %d)'%((ft-hk)%4),'new',(hk+len(blob2))%4)
