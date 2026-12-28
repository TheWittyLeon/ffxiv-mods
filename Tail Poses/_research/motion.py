import re,sys,glob,os,numpy as np
from bones import skels
sk={k:(lambda o,c:o[c[0]][0])(*skels(k)) for k in('ivcs_c1101','ivcs_c0101')}['ivcs_c0101']
def ang(q):
    q=q/np.linalg.norm(q,axis=1,keepdims=True); d=np.clip(abs(q@q.T),0,1); return float(np.degrees(2*np.arccos(d.min())))
for f in sorted(glob.glob('xml/lala*.xml')+glob.glob('xml/graceful*.xml')+glob.glob('xml/van_*idle.xml')+glob.glob('xml/van_*loop.xml')):
    t=open(f,encoding='utf-8',errors='replace').read(); print('##',os.path.basename(f))
    an={m.group(1):m.group(0) for m in re.finditer(r'<hkobject name="(#\d+)" class="hka(?:Interleaved|Spline).*?\n\t\t</hkobject>',t,re.S)}
    for b in re.finditer(r'class="hkaAnimationBinding".*?</hkobject>',t,re.S):
        b=b.group(0); a=an.get(re.search(r'name="animation">([^<]*)',b).group(1),''); idx=[int(v) for v in re.search(r'transformTrackToBoneIndices[^>]*>(.*?)</hkparam>',b,re.S).group(1).split()]
        tail=[(i,sk[v]) for i,v in enumerate(idx) if 100<=v<=104]; line='  tail tracks '+str([x for _,x in tail])+' max '+str(max(idx))
        m=re.search(r'name="transforms"[^>]*>(.*?)</hkparam>',a,re.S)
        if m and 'Interleaved' in a:
            v=np.array([float(x) for x in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?',m.group(1))]).reshape(-1,len(idx),10); r={x:round(ang(v[:,i,3:7]),1) for i,x in tail}
            line+=f' frames {len(v)} rotation range deg {r} loop gap {round(float(abs(v[0]-v[-1]).max()),4)} spine {round(ang(v[:,idx.index(sk.index("j_sebo_a")),3:7]),1)}'
        else: line+=' (spline-compressed, motion not decoded)'
        print(line)
