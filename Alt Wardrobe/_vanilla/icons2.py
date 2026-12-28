import icons as Q,re
from PIL import Image,ImageDraw,ImageFont
S={"Howl":["35:cape|mantle|cloak|shoulder|pelisse|surcoat","35:open.*shirt|\\bshirt\\b|blouse|chemise","40:pendant|teardrop|aquamarine|sapphire|necklace$","41:sapphire|aquamarine|drop|turquoise"],
"Edward":["35:\\bhood|parka|raincoat|cowl","35:\\bred\\b|crimson|scarlet|vermil|ruby","38:\\bred\\b|platform|rubber|combat boots|high-top"],
"Beat / Roxas":["35:tank|undershirt|sleeveless|vest$","34:skull|bandana|beanie","38:sneaker|high-top|street|sport|basketball","36:cropped|baggy|loose|wide","42:chain|stud|spike"],
"Haku":["35:tunic of|joi$|dogi|samue|hitatare|kosode|jinbei|smock","36:sarouel|gaskins|tonban|culottes|kohakama$","38:sandals|zori|waraji|geta"]}
R=[]
for k,l in S.items():
    s=[]
    for p in l:
        c,r=p.split(":",1);d={}
        for x in Q.N.values():
            if x[6][2]==int(c) and x[2]>(5000 if int(c) not in(40,41,42) else 0) and re.search(r,x[1],re.I):d.setdefault(x[2],x)
        s+=list(d.values())[:13]
    R.append((k,s[:39]))
H=sum(30+((len(s)+12)//13)*150 for _,s in R);im=Image.new("RGB",(1690,H),(40,42,48));d=ImageDraw.Draw(im);f=ImageFont.truetype("arial.ttf",11);y=0
for k,s in R:
    d.text((6,y+6),k,fill="white",font=ImageFont.truetype("arial.ttf",18));y+=30
    for i,x in enumerate(s):
        p=Q.icon(x[7][0]);X,Y=(i%13)*130,y+i//13*150
        if p:q=Image.open(p).convert("RGBA").resize((104,104));im.paste(q,(X+10,Y),q)
        d.text((X+4,Y+106),x[1][:22]+"\n"+x[1][22:44]+f" {x[2]}",fill=(220,220,220),font=f)
    y+=((len(s)+12)//13)*150
im.save(Q.W+"/check2.png");print(im.size,[len(s) for _,s in R])
