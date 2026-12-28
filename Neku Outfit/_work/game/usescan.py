import os,re
r="F:/dpenumbra";pat=re.compile(rb"(e6268|e6222|a0097)");p2=re.compile(rb'"(?:PrimaryId|SetId)":\s*"?(6268|6222|97)"?\s*[,}\r\n]');hit={};n=0
for d in os.scandir(r):
    if not d.is_dir():continue
    for a in os.scandir(d.path):
        if a.name.endswith(".json"):
            b=open(a.path,"rb").read();n+=1;m=set(pat.findall(b))|set(p2.findall(b))
            if m:hit.setdefault(d.name,set()).update(m)
print("json files",n,"USED BY",hit)
