import json,zipfile
G='chara/human/c0701/animation/a0001/bt_common/resident/idle.pap'; Z='files/'+G
with zipfile.ZipFile('Miqote M Idle Tailsway Test.pmp','w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('meta.json',json.dumps({"FileVersion":3,"Name":"Miqote M Idle Tailsway (test)","Author":"Leon","Description":"Test: gentle standing idle with a moving tail for male Miqo'te. Replaces the default standing idle only.","Version":"0.1.0","Website":"","ModTags":[]},indent=2))
    z.writestr('default_mod.json',json.dumps({"Version":0,"Files":{G:Z.replace('/','\\')},"FileSwaps":{},"Manipulations":[]},indent=2)); z.write('miqote_m_idle_tailsway.pap',Z)
with zipfile.ZipFile('Miqote M Idle Tailsway Test.pmp') as z: assert z.read(Z)==open('miqote_m_idle_tailsway.pap','rb').read(); print(z.testzip(),z.namelist())
