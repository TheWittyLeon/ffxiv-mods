import sys
from PIL import Image,ImageDraw,ImageFont
S=sys.argv[1]+"/";O="../renders v2/";f=ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",32);L=lambda o,x,y,t:ImageDraw.Draw(o).text((x,y),t,font=f,fill="white")
op=lambda n:Image.open(S+n).convert("RGB")
o=Image.new("RGB",(2800,2154))
for r,w in enumerate(("miqote","lalafell")):
    o.paste(op(f"e_{w}_0107_normal_full.png").resize((2800,1077),3),(0,1077*r))
    for c,t in enumerate(("front","three-quarter","side","back")):L(o,700*c+20,1077*r+12,t)
o.save(O+"Cat ears - full body.png");o.save("page/cat-ears.jpg",quality=86)
R=[("Miqo'te, normal ears","e_miqote_0107_normal"),("Lalafell, normal ears","e_lalafell_0107_normal"),("Lalafell, extra large ears","e_lalafell_0107_xl")];o=Image.new("RGB",(2800,2100))
for r,(t,n) in enumerate(R):
    a=op(n+"_head.png").resize((2100,700),3);o.paste(a,(0,700*r));o.paste(op(n+"_old.png").resize((1400,700),3).crop((700,0,1400,700)),(2100,700*r));L(o,20,700*r+12,t);L(o,2120,700*r+12,"old headband, for comparison")
o.save(O+"Cat ears - heads.png");o.save("page/cat-ears-heads.jpg",quality=86)
h=open("page/index.html").read()
if "cat-ears.jpg" not in h:
    h=h.replace("version 2</h1>\n",'''version 2</h1>
<h2>With cat ears</h2>
<a href="cat-ears.jpg"><img src="cat-ears.jpg" width="2800" height="2154" alt="Miqo'te above and Lalafell below, wearing the outfit with fluffy cat ears and headphones, from the front, three-quarter, side and back"></a>
<p>Close-ups with the new headband, which passes in front of the ears. The last picture in each row is the old headband.</p>
<a href="cat-ears-heads.jpg"><img src="cat-ears-heads.jpg" width="2800" height="2100" alt="Head close-ups: Miqo'te with normal ears, Lalafell with normal ears, Lalafell with extra large ears"></a>
''').replace("<h2>Overview: all views","<h2>Without cat ears: all views").replace("Two render sheets of version 2","Render sheets of version 2").replace("The first shows every view, the second five test poses","Shows it with cat ears and headphones, then every view without them, then five test poses")
    open("page/index.html","w").write(h)
