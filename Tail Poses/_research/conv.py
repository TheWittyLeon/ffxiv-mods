import struct,subprocess,os,re,glob,sys
sys.stdout.reconfigure(encoding='utf-8')
T='E:/custom14mods/_tools/TexTools/'
for p in sorted(glob.glob('skel/*.sklb')+glob.glob('vanilla/*')+glob.glob('pap/*.pap')):
    d=open(p,'rb').read(); n=os.path.basename(p).rsplit('.',1)[0].replace('chara_human_','van_').replace('animation_a0001_bt_common_','').replace('skeleton_base_b0001_','')
    if d[:4]==b'pap ':
        na,mid=struct.unpack_from('<HH',d,8); inf,hk,ft=struct.unpack_from('<III',d,14); names=[d[inf+i*40:inf+i*40+32].split(b'\0')[0].decode() for i in range(na)]
        blob=d[hk:ft]; hdr=f'model c{mid:04d} anims {names}'
    else:
        hk=struct.unpack_from('<I',d,12)[0]; blob=d[hk:]; hdr=f'sklb ver {d[4:8]} hk {hk}'
    x=os.path.abspath('xml/'+n)
    if not os.path.exists(x+'.xml'):
        open(x+'.hkx','wb').write(blob)
        r=subprocess.run([T+'NotAssetCc.exe',x+'.hkx',x+'.xml'],cwd=T,capture_output=True,text=True)
        if not os.path.exists(x+'.xml'): print(n,'FAIL',r.stdout[-200:],r.stderr[-200:]); continue
    t=open(x+'.xml',encoding='utf-8',errors='replace').read()
    print('##',n,hdr,len(t),sorted(set(re.findall(r'class="(\w+)"',t))))
    for a in re.finditer(r'class="hkaAnimationBinding".*?</hkobject>',t,re.S):
        b=a.group(0); m=re.search(r'transformTrackToBoneIndices[^>]*>(.*?)</hkparam>',b,re.S)
        idx=[int(v) for v in m.group(1).split()] if m else []
        print('   bind',re.findall(r'originalSkeletonName[^>]*>([^<]*)',b),'blend',re.findall(r'blendHint[^>]*>([^<]*)',b),'tracks',len(idx),'min/max',(min(idx),max(idx)) if idx else None)
    for a in re.finditer(r'class="hkaSkeleton".*?name="parentIndices"[^>]*numelements="(\d+)"',t,re.S): print('   skeleton bones',a.group(1),re.findall(r'<hkparam name="name">([^<]*)',a.group(0))[:1])
    for a in re.findall(r'name="(duration|numberOfTransformTracks|numFrames)"[^>]*>([^<]*)',t): print('   ',a,end='')
    print()
