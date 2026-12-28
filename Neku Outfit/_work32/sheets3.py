import sys;from PIL import Image
S,O=sys.argv[1:3];I=lambda n:Image.open(f"{S}/{n}.png").convert("RGB")
def st(L,out,cols=1):
    w,h=L[0].size;o=Image.new("RGB",(w*cols,h*-(-len(L)//cols)),L[0].getpixel((3,3)));[o.paste(x,(w*(i%cols),h*(i//cols))) for i,x in enumerate(L)];o.save(f"{O}/{out}.png");return o
def jp(o,w,n):o.resize((w,round(o.height*w/o.width)),Image.LANCZOS).save(f"page/{n}.jpg",quality=88)
for i,w in((1,"Miqote"),(2,"Lalafell")):I(f"v{i}").save(f"{O}/{w} - four views.png");I(f"h{i}").save(f"{O}/{w} - head close-ups.png")
jp(st([I("v1"),I("v2")],"Overview v3"),1800,"overview3");jp(st([I("h1"),I("h2")],"Heads v3"),1800,"heads3");c=[I(f"c{i}") for i in(1,2,3,4)];jp(st(c,"Texture close-ups v3",2),2000,"closeups3")
for w in("miqote","lalafell"):jp(st([I(f"p_{w}_{n}") for n in("idle","armsdown","legup","sitting","running")],f"{w.capitalize()} - poses v3",3),2400,f"poses3-{w}")
