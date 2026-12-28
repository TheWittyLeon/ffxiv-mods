import bpy,sys,math
from mathutils import Vector
R='E:/custom14mods/Tail Poses/Miqote Idle Test/'; mode=sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=R+'miqote_m_idle_tailsway.blend'); sc=bpy.context.scene
w=bpy.data.worlds.new('w'); sc.world=w; w.color=(.55,.57,.6)
bpy.ops.mesh.primitive_plane_add(size=6); fl=bpy.context.object; m=bpy.data.materials.new('floor'); m.diffuse_color=(.45,.47,.5,1); fl.data.materials.append(m)
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_shadows=True; sh.show_cavity=True; sc.display.render_aa='8'
cd=bpy.data.cameras.new('c'); cd.type='ORTHO'; cam=bpy.data.objects.new('c',cd); sc.collection.objects.link(cam); sc.camera=cam
def view(a,scale=2.0,z=.93,el=4):
    a=math.radians(a); e=math.radians(el); d=Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e))); cam.location=Vector((0,.1,z))+d*6; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); cd.ortho_scale=scale
sc.render.image_settings.file_format='PNG'
if mode=='stills':
    sc.render.resolution_x,sc.render.resolution_y=420,620
    for n,a in(('front',0),('side',90),('back',180)):
        view(a)
        for f in(0,30,60,90,120,150): sc.frame_set(f); sc.render.filepath=f'{R}work/stills/{n}_{f:03d}.png'; bpy.ops.render.render(write_still=True)
else:
    # front and back side by side, two loops
    col=bpy.data.collections.new('char'); 
    for o in list(sc.collection.objects):
        if o.type=='ARMATURE' or (o.type=='MESH' and o.parent): sc.collection.objects.unlink(o); col.objects.link(o)
    for x,r in((-.62,.45),(.62,math.pi-.35)):
        e=bpy.data.objects.new('inst',None); e.instance_type='COLLECTION'; e.instance_collection=col; e.location=(x,0,0); e.rotation_euler=(0,0,r); sc.collection.objects.link(e)
    for fc in next(o for o in col.objects if o.type=='ARMATURE').animation_data.action.layers[0].strips[0].channelbags[0].fcurves: fc.modifiers.new('CYCLES')
    sc.render.resolution_x,sc.render.resolution_y=960,800; sc.frame_end=359; view(0,2.5)
    im=sc.render.image_settings; im.media_type='VIDEO'; im.file_format='FFMPEG'; sc.render.ffmpeg.format='MPEG4'; sc.render.ffmpeg.codec='H264'; sc.render.ffmpeg.constant_rate_factor='HIGH'
    sc.render.filepath=R+'preview_front_and_back.mp4'; sc.render.use_file_extension=False; bpy.ops.render.render(animation=True)
