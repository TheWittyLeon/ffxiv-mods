import bpy,numpy as np,sys
W=r"E:/custom14mods/Neku Outfit/_work/"
for f in("tbsex_base","flux_base"):
    bpy.ops.wm.open_mainfile(filepath=f"E:/custom14mods/_bases/{f}.blend")
    P=[];Wt=[];n=0;arm=[]
    for o in bpy.data.objects:
        if o.type!='MESH' or not o.data.vertices or 'top_e' in str([m.name for m in o.data.materials if m]):continue
        for v in o.data.vertices:
            P.append(o.matrix_world@v.co); w={o.vertex_groups[g.group].name:g.weight for g in v.groups}
            a=sum(x for k,x in w.items() if any(t in k for t in('ude','_te','hiji','hkata','hito','naka','kusu','_ko_','oya'))); arm.append(a); Wt.append(o.name)
    P=np.array(P);arm=np.array(arm);print("==",f,len(P))
    top=P[:,2].max()
    for z in np.linspace(0,top,41):
        m=(abs(P[:,2]-z)<top/90)&(arm<.5);q=P[m]
        r=q[q[:,0]>0]
        if len(r):print("z%.3f body x %.3f..%.3f y %.3f..%.3f"%(z,r[:,0].min(),r[:,0].max(),r[:,1].min(),r[:,1].max()),end="  ")
        c=q[abs(q[:,0])<top*.02]
        if len(c):print("centre y %.3f..%.3f"%(c[:,1].min(),c[:,1].max()),end="")
        print()
    a=P[(arm>=.5)&(P[:,0]>0)]
    for x in np.linspace(a[:,0].min(),a[:,0].max(),12):
        q=a[abs(a[:,0]-x)<top/80]
        if len(q):print("arm x%.3f z %.3f..%.3f y %.3f..%.3f"%(x,q[:,2].min(),q[:,2].max(),q[:,1].min(),q[:,1].max()))
