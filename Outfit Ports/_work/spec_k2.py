import json
k=json.load(open("sk1.json"));it=k["panels"][0]["items"]
a="kiryu/c0101e0809_dwn.db";o=[dict(i,db=a,meshes=[i["meshes"][0]+1]) for i in it[:3]]
P=[{"items":o,"view":[-1,-.6,.1],"target":[.06,0,.55],"scale":.5},{"items":it[:3],"view":[-1,-.6,.1],"target":[.06,0,.2],"scale":.22},{"items":[dict(it[0],color=[.5,.5,.5],tex=None,normal=None)],"view":[-1,-.6,.1],"target":[.06,0,.2],"scale":.22}]
json.dump({"out":"kiryu/zoom.png","res":[640,640],"cols":3,"panels":P},open("sk2.json","w"))
