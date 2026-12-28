import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wlib import *
w=sys.argv[-1];B=add_skirt_bones(bpy.data.objects["Skeleton"],w)
for k in sorted(B):
    if k.endswith("_r") or not k.startswith(("j_sk","j_asi","j_ude","j_te","j_se","j_ko","j_ku","n_h","j_sa")):continue
    print("BONE",w,k,B[k].round(3).tolist())
