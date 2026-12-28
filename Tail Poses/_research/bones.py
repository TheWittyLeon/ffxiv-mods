import re,sys,glob,os
import numpy as np
def skels(n):
    t=open(n if n.endswith('.xml') else f'xml/{n}.xml',encoding='utf-8',errors='replace').read(); out={}
    for o in re.finditer(r'<hkobject name="(#\d+)" class="hkaSkeleton".*?\n\t\t</hkobject>',t,re.S):
        s=o.group(0); m=re.search(r'name="bones"[^>]*>(.*?)<hkparam name="referencePose"',s,re.S)
        out[o.group(1)]=([x for x in re.findall(r'<hkparam name="name">([^<]*)',m.group(1))],[int(v) for v in re.search(r'name="parentIndices"[^>]*>(.*?)</hkparam>',s,re.S).group(1).split()])
    c=re.search(r'class="hkaAnimationContainer".*?name="skeletons"[^>]*>(.*?)</hkparam>',t,re.S).group(1).split()
    return out,c
if __name__=='__main__':
    for n in ['van_c0101_skl_c0101b0001','van_c0801_skl_c0801b0001','van_c1401_skl_c1401b0001','van_c1701_skl_c1701b0001','van_c1101_skl_c1101b0001','ivcs_c0101','ivcs_c0801','ivcs_c1101','ivcs_c1701','flux_c1101']:
        o,c=skels(n); b,p=o[c[0]]
        print('##',n,'container',c,'counts',[len(o[x][0]) for x in c]); 
        print('   tail:',[(i,x,b[p[i]]) for i,x in enumerate(b) if 'sippo' in x or 'tail' in x.lower()],'last 8 vanilla-range:',list(enumerate(b))[96:108])
        if n in('ivcs_c0101','flux_c1101'): print('   custom:',[x for x in b if x.startswith(('iv_','ya_'))]); print('   100+:',b[100:])
