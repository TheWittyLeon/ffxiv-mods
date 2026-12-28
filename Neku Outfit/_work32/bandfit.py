"""blender -b <ear scene .blend> -P bandfit.py -- <who> : tries headband shapes, prints crossings with ears (normal, xl) and hair"""
import sys,os,itertools;W=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,W)
from lib import *
who=sys.argv[-1];src=open(W+"/build2.py").read().split("\n");i=next(k for k,l in enumerate(src) if l.startswith("def build_player"));exec("\n".join(src[:i-1]))
def S(o):
    me=o.data;return Surf([o.matrix_world@v.co for v in me.vertices],[tuple(q.vertices) for q in me.polygons])
race="c0701" if who=="miqote" else "c1101";s=open(W+"/stage.py").read();exec(s[s.index("def dbmesh"):s.index("def alphamat")]);last=5 if who=="miqote" else 6
Ex=S(join("xl",dbmesh(f"{W}/ears/{race}_face_xl/o.db",lambda m,q,a:m!=last,lambda m,q:mat("skin"))));En,H,Fc=S(bpy.data.objects["Kitty Ears"]),S(bpy.data.objects["Hair"]),S(bpy.data.objects["Face"])
b0=dict(p["phones"]);T=[]
G=[(b0["band_top"][0],b0["band_top"][1],b0["lean"],b0["cup"][0])]+([(y,z,l,x) for y in(-.06,-.075,-.09) for z in(.955,.970) for l in(-.05,-.08) for x in(.0965,.104)] if who=="lalafell" else [(y,z,l,.1085) for y in(-.05,-.065) for z in(1.7945,1.803) for l in(-.03,-.05)])
for y,z,l,x in G:
    p["phones"]=dict(b0,band_top=(y,z),lean=l,cup=(x,*b0["cup"][1:]));o=build_phones();s=S(o);n=lambda q:len(s.b.overlap(q.b));e=min(s.near(q)[3] for q in En.P);print("BAND",who,(y,z,l,x),"ears",n(En),"xl",n(Ex),"hair",n(H),"face",n(Fc),"ear gap mm",round(e*1000,1));bpy.data.objects.remove(o)
