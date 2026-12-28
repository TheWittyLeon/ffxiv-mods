import icons as Q,re,json
from PIL import Image,ImageDraw,ImageFont
S=[("157 Howl","PARTLY: shirt and pendant yes, the coat no",["Spring Shirt","Bard's Shirt","Wayfarer's Necklace","Dated Aquamarine Earrings","Noir Slacks","Boulevardier's Ruffled Shirt"]),
("169 Edward Elric","NOT IN GAME: only loose cousins of single pieces",["Vermilion Cloak of Casting","Noir Longcoat","Scion Chronocler's Cowl","Educand's Jacket","Leonhart Bottoms","Leonhart Boots"]),
("154 Beat","NOT IN GAME: plain caps and cropped trousers only",["Leisurewear Knit Cap","Flannel Knit Cap","Martial Artist's Sleeveless Vest","Cropped Wool Slops","Loose Fit Cargo Trousers","Street High-top Shoes"]),
("155 Roxas","NOT IN GAME: street jackets, no checker or red collar",["Street Jacket","Air Cell Jacket","Moonfire Vest","Street Cargo Trousers","Loose Fit Cargo Trousers","Neon Street Shoes"]),
("158 Haku","PARTLY: a white suikan, gathered trousers, sandals",["Lord's Suikan","Shishu Bujin Hitatare","Oasis Sarouel","Rainbow Sarouel of Scouting","Island Resort Loop Sandals","Isle Vacationer's Sandals"])]
im=Image.new("RGB",(1240,5*250+60),(34,36,42));d=ImageDraw.Draw(im);F=lambda s:ImageFont.truetype("arial.ttf",s);d.text((20,16),"Closest items already in the game (icons, compared by eye)",fill="white",font=F(26));y=64
for k,v,l in S:
    d.text((20,y),k,fill="white",font=F(24));d.text((270,y+4),v,fill=(255,205,120),font=F(19))
    for i,n in enumerate(l):
        x=Q.N[n];p=Q.icon(x[7][0]);q=Image.open(p).convert("RGBA").resize((150,150),Image.LANCZOS);im.paste(q,(22+i*203,y+36),q);w=n.split();a="";b=""
        for t in w:
            if len(a+t)<20 and not b:a+=t+" "
            else:b+=t+" "
        d.text((22+i*203,y+190),a+"\n"+b,fill=(215,215,215),font=F(16))
    y+=250
im.save("../Closest vanilla items - first five.jpg",quality=92)
N={34:"met",35:"top",36:"dwn",37:"glv",38:"sho"};A={40:"nek",41:"ear",42:"wrs",43:"rir"}
txt=open(r"E:\custom14mods\_inventory\library_scan.json",encoding="utf8").read();E=set(re.findall(r"(e\d{4}_(?:met|top|dwn|glv|sho)|a\d{4}_(?:nek|ear|wrs|rir|ril))",txt));used={x[:5] for x in E}|set(re.findall(r"/([ea]\d{4})/",txt));print("lib",len(used),sorted(used))
for s in (6058,6149,6070,6038,6135,6136,6157,6173,365,6159,6097,6118,6141,6146,6161,6076,6195,6209,6067,6062,6269):
    r={}
    for x in Q.N.values():
        if x[2]==s and x[6][2] in N:r.setdefault(N[x[6][2]],[]).append(x[1])
    print(s,"IN USE" if f"e{s:04d}" in used else "free",{k:(v[0],len(v)) for k,v in r.items()})
for s in(142,2,134,147,153,156,115):print("a",s,f"a{s:04d}" in used,[x[1] for x in Q.N.values() if x[2]==s and x[6][2] in A][:6])
