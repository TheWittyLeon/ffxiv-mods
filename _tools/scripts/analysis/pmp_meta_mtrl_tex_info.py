import json, re, struct, glob, os, sys
W=sys.argv[1]
m=json.load(open(W+'/meta.json',encoding='utf-8-sig'))
for g in m['Groups']:
    if g['Name'] in ('install','pattern'):
        for o in g['Options'][:1] if g['Name']=='pattern' else g['Options']:
            print(g['Name'],o['Name'],json.dumps(o['Files'],indent=0))
for o in [x for x in m['Groups'] if x['Name']=='pattern'][0]['Options']:
    print('PAT',o['Name'],list(o['Files'].values()))
for p in glob.glob(W+'/*.mtrl'):
    b=open(p,'rb').read(); print(os.path.basename(p), re.findall(rb'[\x20-\x7e]{5,}',b))
FMT={0x1450:'A8R8G8B8',0x3420:'BC1',0x3431:'BC3',0x6230:'BC5',0x6432:'BC7'}
for p in glob.glob(W+'/*.tex'):
    h=open(p,'rb').read(16); a,f,w,hh,d,mp=struct.unpack_from('<IIHHHB',h); print(os.path.basename(p),FMT.get(f,hex(f)),w,hh,mp&0x7f)
