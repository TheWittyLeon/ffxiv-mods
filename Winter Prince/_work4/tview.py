"""blender -b "Neku v3.2 textured - X.blend" -P tview.py -- <who> <out.blend> [pose.blend] : swaps the flat materials for the painted textures (index colours + shading, relief, fabric grain of the game's tile textures)"""
import bpy,sys,os,json;W=os.path.dirname(os.path.abspath(__file__));who,out=sys.argv[sys.argv.index("--")+1:][:2];D=bpy.data.objects
PC={"Prince Coat":"coat","Prince Trousers":"pants","Prince Gloves":"gloves","Prince Boots":"boots","Prince Cape":"cape","Optional circlet":"circlet",**{o.name:"fur" for o in D if o.type=="MESH" and o.name.startswith("Prince") and "ur" in o.name and ("fur" in o.name or "core" in o.name)}}
def im(p,srgb=False):
    i=bpy.data.images.load(p,check_existing=True);i.colorspace_settings.name="sRGB" if srgb else "Non-Color";i.alpha_mode="CHANNEL_PACKED";return i
for n,k in PC.items():
    o=D[n];J=json.load(open(f"{W}/tex/{who}/out/{k}.json"));rows={r["name"]:r for r in J["rows"]};T=f"{W}/tex/{who}/out/{k}_"
    for i,m0 in enumerate(list(o.data.materials)):
        r=rows.get(m0.name[5:])
        if not r:continue
        m=bpy.data.materials.new(f"{k}_{r['name']}");m.use_nodes=True;nt=m.node_tree;b=next(x for x in nt.nodes if x.type=="BSDF_PRINCIPLED");L=nt.links.new
        def tex(p,s=False):t=nt.nodes.new("ShaderNodeTexImage");t.image=im(p,s);return t
        L(tex(T+"prev.png",True).outputs[0],b.inputs["Base Color"]);sp=nt.nodes.new("ShaderNodeSeparateColor");L(tex(T+"rm.png").outputs[0],sp.inputs[0]);L(sp.outputs[0],b.inputs["Roughness"]);L(sp.outputs[1],b.inputs["Metallic"]);J["alpha"] and L(sp.outputs[2],b.inputs["Alpha"]);b.inputs["Specular IOR Level"].default_value=.35
        nm=nt.nodes.new("ShaderNodeNormalMap");base=tex(T+"norm.png").outputs[0]
        if J["alpha"]:s1=nt.nodes.new("ShaderNodeSeparateColor");c1=nt.nodes.new("ShaderNodeCombineColor");L(base,s1.inputs[0]);L(s1.outputs[0],c1.inputs[0]);L(s1.outputs[1],c1.inputs[1]);c1.inputs[2].default_value=1;base=c1.outputs[0]
        if r["strength"]>0:
            uv=nt.nodes.new("ShaderNodeUVMap");mp=nt.nodes.new("ShaderNodeMapping");mp.inputs["Scale"].default_value=(r["scale"],)*3;L(uv.outputs[0],mp.inputs[0]);t=tex(f"{W}/game/tp/tile_{r['tile']}.png");L(mp.outputs[0],t.inputs[0])
            v=nt.nodes.new("ShaderNodeVectorMath");v.operation="SUBTRACT";v.inputs[1].default_value=(.5,.5,1);L(t.outputs[0],v.inputs[0]);s=nt.nodes.new("ShaderNodeVectorMath");s.operation="SCALE";s.inputs["Scale"].default_value=r["strength"];L(v.outputs[0],s.inputs[0]);a=nt.nodes.new("ShaderNodeVectorMath");a.operation="ADD";L(base,a.inputs[0]);L(s.outputs[0],a.inputs[1]);base=a.outputs[0]
        L(base,nm.inputs["Color"]);L(nm.outputs[0],b.inputs["Normal"]);o.data.materials[i]=m
bpy.ops.wm.save_as_mainfile(filepath=out,copy=True)
