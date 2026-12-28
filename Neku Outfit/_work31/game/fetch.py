import subprocess,os
CT=r"E:\custom14mods\_tools\TexTools";W=os.path.dirname(os.path.abspath(__file__))
def x(g,o):
    o=os.path.join(W,o)
    if not os.path.exists(o):subprocess.run([CT+r"\ConsoleTools.exe","/extract",g,o],cwd=CT,capture_output=True)
    return os.path.exists(o)
x("chara/xls/equipmentparameter/equipmentparameter.eqp","eqp.bin")
for r in("c0101","c0701","c1101"):
    x(f"chara/xls/charadb/equipmentdeformerparameter/{r}.eqdp",f"{r}_equip.eqdp");x(f"chara/xls/charadb/accessorydeformerparameter/{r}.eqdp",f"{r}_acc.eqdp")
x("exd/classjobcategory.exh","cjc.exh");x("exd/classjobcategory_0_en.exd","cjc.exd")
print(sum(x(f"exd/item_{i}_en.exd",f"item_{i}.exd") for i in range(0,53000,500)),"item pages")
