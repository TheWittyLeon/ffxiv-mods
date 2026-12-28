from bake_diffuse import bake,table
b="ballbusters/src/default/chara/equipment/e6003/material/v0001/mt_c0101e6003_sho_%s.mtrl"
for s in "bcd": t=f"ballbusters/tex/c0101e6003_sho_{s}_"; bake(b%s,t+"id.png",f"ballbusters/tex/bake_{s}.png",norm=t+"n.png")
k="kiryu/src/chara/equipment/e0809/material/v0001/mt_c0101e0809_dwn_%s.mtrl"; t="kiryu/tex/v01_c0101e0809_dwn_"
bake(k%"b",t+"b_id_9ec15950.png","kiryu/tex/bake_b.png",diff=t+"b_d_0b6c0e4d.png",norm=t+"b_n_d9810bef.png")
bake(k%"c",t+"c_id_3a0b9395.png","kiryu/tex/bake_c.png",norm=t+"c_n_e56c20b4.png")
bake(k%"d",t+"d_id_660068da.png","kiryu/tex/bake_d.png",norm=t+"d_n_5a5778f9.png")
