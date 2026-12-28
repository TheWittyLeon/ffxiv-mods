"""blender -b "<v2 blend>" -P earscene.py -- <who> <hair 0154|0107> <normal|xl> <out.blend> : swaps Face/Hair for the ear pack's own face, ears and earless hair (pack models, unmoved)"""
import sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
src=open(W+"/stage.py").read();exec(src[src.index("def dbmesh"):src.index("def alphamat")].replace("1-R[li,4]","R[li,4]"))   # db v already runs bottom-up like Blender
who,hair,size,out=sys.argv[-4:];race="c0701" if who=="miqote" else "c1101";E=W+"/ears/";D=bpy.data.objects
for n in("Face","Hair"):bpy.data.objects.remove(D[n],do_unlink=True)
BROWN=(.23,.125,.07)
def texmat(name,png,alpha_png,gain,tint=BROWN,cut=.4,lum=True):
    m=bpy.data.materials.new("neku_"+name);m.use_nodes=True;nt=m.node_tree;b=next(x for x in nt.nodes if x.type=="BSDF_PRINCIPLED");b.inputs["Roughness"].default_value=.6;b.inputs["Specular IOR Level"].default_value=.25
    def tex(p):
        t=nt.nodes.new("ShaderNodeTexImage");im=bpy.data.images.load(p,check_existing=True);im.colorspace_settings.name="Non-Color";im.alpha_mode="CHANNEL_PACKED";t.image=im;return t
    t=tex(png)
    if lum:
        g=nt.nodes.new("ShaderNodeRGBToBW");nt.links.new(t.outputs["Color"],g.inputs[0]);s=g.outputs[0]
    else:s=t.outputs["Alpha"]
    k=nt.nodes.new("ShaderNodeMath");k.operation="MULTIPLY";k.inputs[1].default_value=gain;nt.links.new(s,k.inputs[0]);v=nt.nodes.new("ShaderNodeVectorMath");v.operation="SCALE";v.inputs[0].default_value=tint;nt.links.new(k.outputs[0],v.inputs["Scale"]);nt.links.new(v.outputs[0],b.inputs["Base Color"])
    a=tex(alpha_png);g=nt.nodes.new("ShaderNodeMath");g.operation="GREATER_THAN";g.inputs[1].default_value=cut;nt.links.new(a.outputs["Alpha"],g.inputs[0]);nt.links.new(g.outputs[0],b.inputs["Alpha"]);return m
fd=f"{E}{race}_face{'_xl' if size=='xl' else ''}/";hd=f"{E}{race}_h{hair}/";T="E:/custom14mods/_downloads/fbx/"
fur=texmat("earfur",T+"toshio_mask.png",T+"toshio_norm.png",1.25,lum=False)
last=5 if who=="miqote" else 6
ear=join("Kitty Ears",dbmesh(fd+"o.db",lambda m,p,a:m!=last,lambda m,p:fur))
if who=="miqote":
    skip=lambda m,p,a:m==5 or m==3 or a not in("",) and m==0 and p in(1,2) or (m in(1,2) and a!="")
    fm=lambda m,p:mat("eye") if m==1 or m==4 else (alphamat2("brow",fd+"mt_c0701f0001_etc_a_d.png") if m==2 else mat("skin"))
else:
    skip=lambda m,p,a:m in(1,4,6) or "atr_hig" in a
    fm=lambda m,p:mat("eye") if m in(2,5) else (alphamat2("brow",fd+"mt_c1101f0001_etc_a_d.png") if m==3 else mat("skin"))
def alphamat2(n,png):return texmat(n,png,png,.6)
f=join("Face",dbmesh(fd+"o.db",skip,fm))
hp=[x for x in os.listdir(hd) if x.endswith("_hir_a_d.png")][0];hm=texmat("hair_tex",hd+hp,hd+hp,2.0)
h=join("Hair",dbmesh(hd+"o.db",lambda m,p,a:False,lambda m,p:mat("darkgrey") if hair=="0154" and m==0 else hm))
def S(o):
    me=o.data;return Surf([o.matrix_world@v.co for v in me.vertices],[tuple(q.vertices) for q in me.polygons])
old=D["Neku Headphones"];b2=open(W+"/build2.py").read().split("\n");bi=next(k for k,x in enumerate(b2) if x.startswith("def build_player"));A0=list(sys.argv);sys.argv=[who];NS={"__name__":"b2","__file__":W+"/build2.py"}
exec("\n".join(b2[:bi-1]),NS);sys.argv=A0;ph=NS["p"]["phones"]
for y,z,ln,x in ([(-.060,1.785,-.045,.1085),(-.060,1.779,-.045,.1085),(-.070,1.779,-.05,.104)] if who=="miqote" else [(-.060,.955,-.05,.104),(-.060,.963,-.05,.104)]):
    ph.update(band_top=(y,z),lean=ln,cup=(x,*ph["cup"][1:]));t_=NS["build_phones"]();print("TRY",who,(y,z,ln,x),{nm:len(S(t_).b.overlap(S(D[nm]).b)) for nm in("Kitty Ears","Hair","Face")});bpy.data.objects.remove(t_)
y,z,ln,x=dict(miqote=(-.062,1.779,-.05,.1005),lalafell=(-.060,.963,-.05,.104))[who];ph.update(band_top=(y,z),lean=ln,cup=(x,*ph["cup"][1:]));new=NS["build_phones"]();new.name="Neku Headphones (cat ears)"
g=new.vertex_groups.new(name="j_kao");g.add(range(len(new.data.vertices)),1.,"REPLACE");m=new.modifiers.new("Armature","ARMATURE");m.object=D["Skeleton"];new.parent=D["Skeleton"]
for nm in("Kitty Ears","Face","Hair"):
    o=D[nm];g=o.vertex_groups.new(name="j_kao");g.add(range(len(o.data.vertices)),1.,"REPLACE");m=o.modifiers.new("Armature","ARMATURE");m.object=D["Skeleton"]
for tag,ho in(("v2 band",old),("new band",new)):
    hs=S(ho)
    for nm in("Kitty Ears","Hair","Face"):
        s=S(D[nm]);print(f"CLASH {who} {hair} {size} {tag}: {nm} crossing pairs {len(hs.b.overlap(s.b))}, gap {min(hs.near(q)[3] for q in s.P)*1000:.1f} mm")
print("COWL",who,hair,"hair/top",len(S(D["Hair"]).b.overlap(S(D["Neku Top"]).b)),"ears/top",len(S(D["Kitty Ears"]).b.overlap(S(D["Neku Top"]).b)))
old.hide_render=True;old.hide_set(True);bpy.ops.wm.save_as_mainfile(filepath=out,copy=True,compress=True)
