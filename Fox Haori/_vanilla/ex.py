import subprocess,os,sys
CT=r"E:\custom14mods\_tools\TexTools";W=os.path.dirname(os.path.abspath(__file__));os.makedirs(W+"/m",exist_ok=True)
B="9141 6126 349 563 540 785 6092 6261 6175 6244 6187 6188 6146 6137 870 6091 6111 6159 6229 6227 6186 6173 6136 6054 6180 6109 6148 6195 6197 6099".split()
L="795 6038 6090 6187 6150 6192 6200 6271 6270 6126 6171 6197 6153 6188 6241 6195 6111 6268 6261 6244 6178 6086".split()
def ex(g,o):
    if not os.path.exists(o):
        r=subprocess.run([CT+r"\ConsoleTools.exe","/extract",g,o],cwd=CT,capture_output=True,text=True)
        if not os.path.exists(o):print("MISSING",g,(r.stdout+r.stderr)[-150:].strip().replace("\n"," | "))
if __name__=="__main__":
    for l,s in((B,"top"),(L,"dwn")):
        for i in l:
            i=int(i);ex(f"chara/equipment/e{i:04d}/model/c0101e{i:04d}_{s}.mdl",f"{W}\\m\\e{i:04d}_{s}.db")
    print(len(os.listdir(W+"/m")))
