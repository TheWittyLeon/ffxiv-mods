"""python icons.py : candidate vanilla items per outfit -> icons (read only from the game) + big check sheet"""
import json,re,os,subprocess,sys
from PIL import Image,ImageDraw,ImageFont
W=os.path.dirname(os.path.abspath(__file__));CT=r"E:\custom14mods\_tools\TexTools"
I=json.load(open(r"E:\custom14mods\Neku Outfit\_work\game\items.json"));N={x[1]:x for x in I if x[1]}
C={"3 Grunge flannel":["Loose Fit Overshirt","Flannel Suspenders","Casual Jacket","Lawless Enforcer's Jacket","~denim|jeans|Twill Trousers","~Checked|Check |Plaid|Tartan","Street Top","~Boulevardier.*Shirt"],
"30 Emo":["Crystarium Rebel's Top","Rebel Coat","Crystarium Rebel's Halftights","~Rebel Trousers|Rebel.*Bottoms","Street Cap","Neon Street Cap","~T-shirt|Tee$|Tour ","~V-neck|Tank"],
"32 Biker":["Calfskin Rider's Jacket","~Calfskin Rider","Rebel Coat","Lawless Enforcer's Jacket","~Leather Jacket$","~Biker|Motor","Street Jacket"],
"35 Red flares":["Bell-bottom Twill Trousers","Stonewashed Bell-bottom Twill Trousers","Avalanche Leader's Sunglasses","Maritime Mirrored Sunglasses","~Rider's (Bottoms|Trousers|Slacks)","~Bouncer","~Open-collar|Resort Shirt"],
"67 Star mage":["Astronomia Chiton","Ivalician Astrologer's Tunic","Star Captain Coat","Star Admiral's Coat","~Constellation Top","~Welkin Robe","~Ornate Star Velvet Himation of Casting","Star Velvet Himation of Casting","Evenstar Coat","~Soothsayer|Astrologia|Stargazer|Welkin|Ephemer"],
"68 Storm caller":["~Hailstorm Coat of Casting","Rebel Coat","~Raiden|Thunder.*Coat|Levin","Lucian Prince's Jacket","~Neo-Ishgardian.*Casting|Edengate Coat of Casting"],
"154 Beat":["Flannel Knit Cap","Kupo Knit Cap","Leisurewear Knit Cap","Martial Artist's Sleeveless Vest","Baggy Twill Trousers","Loose Fit Cargo Trousers","~Critical Hit A-1","~Short Pants|Half Pants|Quarterpants$|Shorts$"],
"155 Roxas":["Street Jacket","Street Cargo Trousers","Neon Street Blouson","Neon Street Cargo Trousers","Air Cell Jacket","~Leonhart","Varsity Jacket","~Hooded Jacket"],
"157 Howl":["Harlequin's Acton","Bard's Shirt","Boulevardier's Ruffled Shirt","Paramour's Pendant","Appointed Jacket","~Poet's Shirt|Draped Top|Open Shirt|Pirate's Shirt","~Troupe|Jester|Diamond Coat"],
"158 Haku":["Lord's Suikan","Lady's Suikan","Far Eastern Schoolboy's Hakama","~Jinbei|Shisui Kohakama|Joi of","~Resshi","~Leal Samurai|Shishu|Kannushi|Onmyoji"],
"165 Phoenix Wright":["Lawless Enforcer's Jacket","Appointed Jacket","Appointed Slacks","Collegiate Blazer (Tie)","Best Man's Jacket","Educand's Jacket","~Noir|Bouncer's|Necktie|Formal","~Butler's Jacket","~Business|Barrister"],
"169 Edward Elric":["Alchemist's Coat","~Antiquated Seventh Hell Coat","~Leonhart|Lone Wolf Coat|Red.*Coat","Scion Adventurer's Jacket","Hooded.*","~Hooded.*(Coat|Tunic)|Crimson.*Coat|Trench|Longcoat","~Alchemist's Attire|Cauldronking's Coat$"]}
def pick(p):
    if p in N:return [N[p]]
    if p[0]!="~":return []
    s={};[s.setdefault((x[6][2],x[2]),x) for x in N.values() if x[6][2] in(34,35,36,37,38,40) and x[2] and re.search(p[1:],x[1],re.I)];return list(s.values())[:9]
def icon(n):
    o=f"{W}\\ic\\{n:06d}.png"
    if not os.path.exists(o):
        for s in("_hr1",""):
            subprocess.run([CT+r"\ConsoleTools.exe","/extract",f"ui/icon/{n//1000*1000:06d}/{n:06d}{s}.tex",o],cwd=CT,capture_output=True)
            if os.path.exists(o):break
    return o if os.path.exists(o) else None
if __name__=="__main__":
    R=[]
    for k,l in C.items():
        s=[];[s.append(x) for p in l for x in pick(p) if x not in s];R.append((k,s[:20]));print(k,[(x[1],x[2],x[7][0]) for x in s[:20]])
    H=sum(30+((len(s)+9)//10)*150 for _,s in R);im=Image.new("RGB",(1300,H),(40,42,48));d=ImageDraw.Draw(im);f=ImageFont.truetype("arial.ttf",11);y=0
    for k,s in R:
        d.text((6,y+6),k,fill="white",font=ImageFont.truetype("arial.ttf",18));y+=30
        for i,x in enumerate(s):
            p=icon(x[7][0]);X,Y=(i%10)*130,y+i//10*150
            if p:q=Image.open(p).convert("RGBA").resize((104,104));im.paste(q,(X+10,Y),q)
            d.text((X+4,Y+106),x[1][:22]+"\n"+x[1][22:46]+f" e{x[2]}",fill=(220,220,220),font=f)
        y+=((len(s)+9)//10)*150
    im.save(W+"/check.png");print(im.size)
