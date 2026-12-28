"""python mkgame.py <who> : npz -> TexTools dbs -> .mdl (wrapped, unwrapped again and compared)"""
import numpy as np,sqlite3,shutil,struct,sys,os,subprocess,json
W=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[r"E:\custom14mods\Outfit Ports\_work",r"E:\custom14mods\_tools\scripts"]
CT=r"E:\custom14mods\_tools\TexTools";who=sys.argv[1];G=f"{W}/game/{who}";race={"miqote":"c0701","lalafell":"c1101"}[who];BD="E:/custom14mods/Outfit Ports/_work/body/"+("tbse_c0101" if who=="miqote" else "flux_c1101")+"e0000_"
FAC=f"{W}/heads/"+{"miqote":"c0701f0001_fac/c0701f0001_fac.db","lalafell":"c1101f0001_fac/c1101f0001_fac.db"}[who]
def deform(code):
    b=open(f"{W}/game/human.pbd","rb").read();n=struct.unpack_from("<I",b,0)[0];e=next(q for q in(struct.unpack_from("<HHif",b,4+12*i) for i in range(n)) if q[0]==code);o=e[2];c=struct.unpack_from("<I",b,o)[0];no=struct.unpack_from(f"<{c}H",b,o+4);p=4+2*c;p+=(-p)%4;M=np.frombuffer(b[o+p:o+p+48*c],"<f4").reshape(c,3,4);return {b[o+k:b.index(b"\0",o+k)].decode():m.astype(float) for k,m in zip(no,M)}
DF=deform(701) if who=="miqote" else None
PAR={}
for l in open(CT+f"/Skeletons/{'c0101' if who=='miqote' else 'c1101'}b0001.skel",encoding="utf8"):
    if l.strip():j=json.loads(l);PAR[j["BoneName"]]=(j["BoneNumber"],j["BoneParent"])
num={v[0]:k for k,v in PAR.items()}
def dmat(b):
    while b not in DF:
        b=num.get(PAR[b][1]) if b in PAR else None
        if b is None:return np.eye(4)[:3]
    return DF[b]
def load(n,sel=None,native=False):
    d=np.load(f"{G}/{n}.npz",allow_pickle=True);P,N,U,F,Wt=d["P"],d["N"],d["U"],d["F"],list(d["W"]);W0=Wt
    if os.path.exists(f"{G}/{n}_w0.npz"):z=np.load(f"{G}/{n}_w0.npz",allow_pickle=True);assert len(z["P"])==len(P) and abs(z["P"]-P).max()<1e-6 and (z["F"]==F).all(),n;W0=list(z["W"])      # v3.3: the resting shape is still made with the old weights, so it stays exactly the same
    P=np.stack([P[:,0],P[:,2],-P[:,1]],1);N=np.stack([N[:,0],N[:,2],-N[:,1]],1)
    if sel is not None:
        F=F[sel];u=np.unique(F);r=np.zeros(len(P),int);r[u]=np.arange(len(u));F=r[F];P,N,U=P[u],N[u],U[u];Wt=[Wt[i] for i in u];W0=[W0[i] for i in u]
    ws=[]
    for w in Wt:
        x=sorted(w.items(),key=lambda t:-t[1])[:4];s=sum(v for _,v in x);ws.append({k:v/s for k,v in x})
    w0=[]
    for w in W0:x=sorted(w.items(),key=lambda t:-t[1])[:4];s=sum(v for _,v in x);w0.append({k:v/s for k,v in x})
    if DF and not native:      # Midlander-space body -> male Miqo'te, exactly what the game's race deformer does
        M=np.array([sum(v*dmat(b) for b,v in w.items()) for w in w0]);P=np.einsum("nij,nj->ni",M[:,:,:3],P)+M[:,:,3];N=np.einsum("nij,nj->ni",np.linalg.inv(M[:,:,:3]).transpose(0,2,1),N)
    N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9);return dict(P=P,N=N,U=U,F=F,W=ws)
def writedb(out,meshes):
    """meshes: [(material, [(attribute, data)])]"""
    shutil.copyfile(BD+"top.db",out);c=sqlite3.connect(out);cols=[r[1] for r in c.execute("pragma table_info(vertices)")];tmpl=dict(zip(cols,c.execute("select * from vertices limit 1").fetchone()));model=c.execute("select model from models").fetchone();sk={r[0] for r in c.execute("select name from skeleton")}
    for t in("vertices","indices","shape_vertices","parts","meshes","bones","materials"):c.execute(f"delete from {t}")
    for f in(BD+"dwn.db",BD+"glv.db",BD+"sho.db",FAC,f"{W}/game/sk_{'c0101' if who=='miqote' else 'c1101'}.db"):
        for r in sqlite3.connect(f"file:{f}?mode=ro",uri=True).execute("select * from skeleton"):
            if r[0] not in sk:c.execute("insert into skeleton values(%s)"%",".join("?"*len(r)),r);sk.add(r[0])
    for mi,(mat,parts) in enumerate(meshes):
        c.execute("insert into meshes values(?,?,?,?,?)",(mi,model[0] if model else 0,mi,f"Group {mi}","Standard"));c.execute("insert into materials(material_id,name) values(?,?)",(mi,mat));ix={}
        for pn,(at,d) in enumerate(parts):
            c.execute("insert into parts values(?,?,?,?)",(mi,pn,f"Part {pn}",at));rows=[]
            for i in range(len(d["P"])):
                r=dict(tmpl);r.update(mesh=mi,part=pn,vertex_id=i,uv_1_u=float(d["U"][i][0]),uv_1_v=float(d["U"][i][1]))
                for k in list(r):
                    if k.startswith("color"):r[k]=1.
                    if k.startswith(("binormal","tangent","flow")):r[k]=0.
                for k,a in(("uv_2_u",0),("uv_2_v",1)):
                    if k in r:r[k]=float(d["U"][i][a])
                for a,x in enumerate("xyz"):r["position_"+x]=float(d["P"][i][a]);r["normal_"+x]=float(d["N"][i][a])
                w=list(d["W"][i].items())
                for q in range(1,9):
                    if q<=len(w):r[f"bone_{q}_id"]=ix.setdefault(w[q-1][0],len(ix));r[f"bone_{q}_weight"]=float(w[q-1][1])
                    else:r[f"bone_{q}_id"]=None;r[f"bone_{q}_weight"]=None
                rows.append([r[k] for k in cols])
            c.executemany("insert into vertices values(%s)"%",".join("?"*len(cols)),rows);c.executemany("insert into indices values(?,?,?,?)",[(mi,pn,i,int(v)) for i,v in enumerate(d["F"].ravel())])
        miss=[b for b in ix if b not in sk];assert not miss,("bones not in skeleton",miss)
        c.executemany("insert into bones values(?,?,?)",[(mi,i,n) for n,i in ix.items()])
    c.commit();c.close()
def fixattr(f,want):
    """the wrapper adds the vanilla model's hide tags to ours; write exactly the tags we want into the submesh masks"""
    m=Mdl(f);d=m.data;ss,se=m.string_block;p=m.mesh_offset+36*m.mesh_count;names=[]
    for i in range(m.attr_count):o=struct.unpack_from("<I",d,p+4*i)[0];names.append(bytes(d[ss+o:d.index(0,ss+o)]).decode())
    q=p+4*m.attr_count+20*m.terrain_shadow_mesh_count;ch=0
    for mi in range(m.lods[0][1]):
        sm,sc=struct.unpack_from("<HH",d,m.mesh_offset+36*mi+10);assert sc==len(want[mi]),(sc,want[mi])
        for k in range(sc):
            a=q+16*(sm+k)+8;v=sum(1<<names.index(x) for x in want[mi][k]);ch+=struct.unpack_from("<I",d,a)[0]!=v;struct.pack_into("<I",d,a,v)
    open(f,"wb").write(bytes(d));print("   hide tags corrected on",ch,"part(s)") if ch else None
def skin(sl):
    f=f"{G}/skin_{sl}.npz"
    if not os.path.exists(f):return []
    d=np.load(f,allow_pickle=True);o={}
    for a,m in sorted(set(zip(d["attr"],d["mat"]))):
        if "fluxhd_apl" in m:continue      # chest patch, always covered by the shirt
        o.setdefault("/"+m.strip("/").removesuffix(".mtrl")+".mtrl",[]).append((str(a) if "heels" not in str(a) else "",load("skin_"+sl,(d["attr"]==a)&(d["mat"]==m))))
    return list(o.items())
lo=float(load("boots")["P"][:,1].min());h_=max(0,-lo);print("boot sole lowest point",round(lo*1000,2),"mm");heel=f"heels_offset={h_:.4f}" if h_>.0005 else "";M=lambda it,sl,x:f"/mt_{race}{it}_{sl}_wp{x}.mtrl"
E,A="e6040","a0171"
JOB={(E,"met",""):[(M(E,"met",""),[("",load("circlet",native=True))])],(E,"top",""):[(M(E,"top",""),[("",load("coat"))])]+skin("top"),(E,"glv",""):[(M(E,"glv",""),[("",load("gloves"))])]+skin("glv"),(E,"dwn",""):[(M(E,"dwn",""),[("",load("pants"))])]+skin("dwn"),
 (E,"sho",""):[(M(E,"sho",""),[(heel,load("boots"))]),(M(E,"sho","_fur"),[("",load("bootfur"))])]+skin("sho"),(A,"nek",""):[(M(A,"nek",""),[("",load("cape"))]),(M(A,"nek","_fur"),[("",load("capefur"))])]}
from mdl_xform import Mdl
rep=[]
for (it,sl,x),ms in JOB.items():
    base=f"{G}/{race}{it}_{sl}{x}";writedb(base+".db",ms);kind="accessory" if it[0]=="a" else "equipment";gp=f"chara/{kind}/{it}/model/{'c0101' if who=='miqote' else race}{it}_{sl}.mdl"
    src=np.concatenate([d["P"] for _,p in ms for _,d in p]);ok=False
    # ConsoleTools guesses a unit conversion from the size of the model at the reference path, so check the size and try others until it is 1:1
    for ref in[gp]+[f"chara/{kind}/{it}/model/c9999{it}_{sl}.mdl",f"chara/accessory/a0097/model/c0101a0097_rir.mdl",f"chara/accessory/a0097/model/c0101a0097_ear.mdl",f"chara/accessory/a0097/model/c0101a0097_nek.mdl",f"chara/equipment/e6268/model/c0101e6268_glv.mdl",f"chara/equipment/e6040/model/c0101e6040_top.mdl",f"chara/equipment/e6040/model/c1101e6040_top.mdl"]:
        r=subprocess.run([CT+r"\ConsoleTools.exe","/wrap",os.path.abspath(base+".db"),os.path.abspath(base+".mdl"),ref,"/mats"],cwd=CT,capture_output=True,text=True)
        if "saved" not in r.stdout.lower():print("   ref failed",ref,r.stdout[-160:].strip().replace("\n"," "));continue
        m=Mdl(base+".mdl");Q=np.array([p for q in m.positions()[:m.lods[0][1]] for p in q])[:,:3];e=max(abs(Q.min(0)-src.min(0)).max(),abs(Q.max(0)-src.max(0)).max())
        if e<.0005:ok=True;gp=ref;break
        print("   wrong size with",ref,"factor",round(float(np.ptp(Q[:,1])/np.ptp(src[:,1])),3))
    assert ok,("no 1:1 wrap",sl)
    fixattr(base+".mdl",[[x.split(",") if x else [] for x,_ in p] for _,p in ms])
    m=Mdl(base+".mdl");st=[s for s in m.strings() if s.endswith(".mtrl")];n0=m.lods[0][1];got=[st[q["mat"]] for q in m.meshes[:n0]];ic=[q["ic"] for q in m.meshes[:n0]];assert got==[a for a,_ in ms] and ic==[sum(len(d["F"])*3 for _,d in p) for _,p in ms],(got,ic)
    t=base+"_back.db"
    if os.path.exists(t):os.remove(t)
    subprocess.run([CT+r"\ConsoleTools.exe","/unwrap",os.path.abspath(base+".mdl"),os.path.abspath(t),gp],cwd=CT,capture_output=True)
    q="select position_x,position_y,position_z,normal_x,normal_y,normal_z,uv_1_u,uv_1_v from vertices order by mesh,part,vertex_id";A=np.array(sqlite3.connect(base+".db").execute(q).fetchall());c=sqlite3.connect(t);B=np.array(c.execute(q).fetchall());bn=sorted({r[0] for r in c.execute("select name from bones")});bad=[b for b in bn if b not in PAR and b!="j_kao"]
    ga=[r[0] or "" for r in c.execute("select attributes from parts order by mesh,part")];assert [sorted(x.split(",")) for x in ga]==[sorted(a.split(",")) for _,p in ms for a,_ in p],ga
    from collections import defaultdict
    H=defaultdict(list);[H[tuple(k)].append(i) for i,k in enumerate(np.floor(B[:,:3]/.002).astype(int))];wp=wn=wu=0.
    for a in A:
        k=np.floor(a[:3]/.002).astype(int);c_=[i for x in(-1,0,1) for y in(-1,0,1) for z in(-1,0,1) for i in H.get((k[0]+x,k[1]+y,k[2]+z),())];X=B[c_] if c_ else np.full((1,8),99.);du=X[:,6:]-a[6:];du-=np.round(du);co=abs(X[:,:3]-a[:3]).max(1)*1000+abs(du).max(1)*100+(1-X[:,3:6]@a[3:6])*5;q_=co.argmin();wp=max(wp,abs(X[q_,:3]-a[:3]).max()*1000);wn=max(wn,1-X[q_,3:6]@a[3:6]);wu=max(wu,abs(du[q_]).max())
    s=f"round trip {len(A)}->{len(B)} verts, worst pos {wp:.3f} mm, normal {np.degrees(np.arccos(max(-1,1-wn))):.1f} deg, uv {wu:.5f}"
    rep.append(dict(file=os.path.basename(base)+".mdl",tris=sum(ic)//3,verts=len(A),materials=got,bones=bn,attrs=[a for _,p in ms for a,_ in p if a],size=os.path.getsize(base+".mdl")));print("OK",who,sl+x,sum(ic)//3,"tris",len(got),"meshes,",len(bn),"bones, unknown bones",bad,"|",s)
json.dump(rep,open(f"{G}/report.json","w"),indent=1)
