import bpy
for m in bpy.data.materials:
    n=m.name
bpy.data.objects
for o in bpy.data.objects:
    if o.type!="MESH":continue
    c={"Prince Trousers":(1,.1,.1,1),"Prince Boots fur":(1,.9,0,1),"Prince Boots fur.001":(1,.9,0,1),"Prince Boots":(0,.8,.2,1)}.get(o.name)
    if c:
        m=bpy.data.materials.new("dbg");m.use_nodes=True;next(x for x in m.node_tree.nodes if x.type=="BSDF_PRINCIPLED").inputs["Base Color"].default_value=c
        for i in range(len(o.data.materials)):o.data.materials[i]=m
    print("OBJ",o.name)
import sys;bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1],copy=True)
