import json,re,sys
I=json.load(open(r"E:\custom14mods\Neku Outfit\_work\game\items.json"))
cat={35:"Body",36:"Legs",38:"Feet",40:"Neck"}
D={}
for x in I:
    if x[6][2] in cat and x[2]:D.setdefault((x[6][2],x[2]),[]).append(x)
for c in cat:
    print("==",cat[c],sum(k[0]==c for k in D))
    for (k,s),v in sorted(D.items()):
        if k!=c:continue
        n=sorted({x[1] for x in v});lo=min(x[4] for x in v)
        g=lo<=1 and s>5000 or c==40 and lo<=1 or re.search(sys.argv[1],"|".join(n),re.I)
        if g:print(f"{s}:{' / '.join(n[:4])}{'..'+str(len(n)) if len(n)>4 else ''}",end=" ; ")
    print()
