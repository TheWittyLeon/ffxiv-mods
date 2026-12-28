import bpy,sys,os;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W);from tips import tips
tips(bpy.data.objects["Edward Gloves"],bpy.data.objects["Skeleton"]);out=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
bpy.ops.wm.save_as_mainfile(filepath=out[0] if out else bpy.data.filepath,compress=True)
