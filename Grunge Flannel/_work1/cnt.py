import bpy,sys,collections
for o in bpy.data.objects:
    if o.type!='MESH' or not o.name.startswith('Prince'):continue
    me=o.data;me.calc_loop_triangles();c=collections.Counter(me.materials[me.polygons[t.polygon_index].material_index].name for t in me.loop_triangles);print("CNT",o.name,dict(c))
print("LOOSE",[o.name for o in bpy.data.objects if o.type=='MESH' and o.parent is None],[b.name for b in bpy.data.objects['Skeleton'].data.bones][:200])
