import sys
from PIL import Image,ImageDraw,ImageFont
S=sys.argv[1];O="../renders v2/";f=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",34)
def lab(o,x,y,t):ImageDraw.Draw(o).text((x,y),t,font=f,fill="white")
V=["front","three-quarter","side","back","three-quarter back"];o=Image.new("RGB",(650*5,2000))
for r,n in enumerate(("Miqote","Lalafell")):
    for c,v in enumerate(V):o.paste(Image.open(f"{O}{n} - {v}.png").convert("RGB").resize((650,1000),3),(650*c,1000*r));lab(o,650*c+20,1000*r+14,v)
o.save(O+"Overview v2.png");o.save("page/overview.jpg",quality=85)
P=[("idle","idle"),("armsdown","arms almost straight down"),("legup","leg lifted"),("sitting","sitting"),("running","running")];o=Image.new("RGB",(2160,3300))
for c,n in enumerate(("miqote","lalafell")):
    for r,(k,t) in enumerate(P):o.paste(Image.open(f"{S}/p_{n}_{k}.png").convert("RGB").resize((1080,660),3),(1080*c,660*r));lab(o,1080*c+20,660*r+10,t)
o.save(O+"Poses v2.png");o.save("page/pose-test.jpg",quality=85)
