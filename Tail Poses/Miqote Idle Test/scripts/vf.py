import bpy
R='E:/custom14mods/Tail Poses/Miqote Idle Test/'; sc=bpy.context.scene; c=bpy.data.movieclips.load(R+'preview_front_and_back.mp4'); print('VIDEO',c.size[:],c.frame_duration,c.fps)
i=bpy.data.images.load(R+'preview_front_and_back.mp4'); sc.sequence_editor_create()
sc.render.resolution_x,sc.render.resolution_y=960,800; sc.sequence_editor.strips.new_movie('v',R+'preview_front_and_back.mp4',1,1)
for f in(1,46,180,182): sc.frame_set(f); sc.render.filepath=f'{R}work/vf_{f}.png'; bpy.ops.render.render(write_still=True)
