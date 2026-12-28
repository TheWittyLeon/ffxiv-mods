from geo import *
np.set_printoptions(precision=3,suppress=True)
a=skel("body/tbse_c0101e0000_top.db");g=skel("body/flux_c1101e0000_top.db")
print(len(a),len(g))
for b in("j_kosi","j_sebo_a","j_sebo_c","j_ude_a_l","j_ude_b_l"):
    for n,s in(("mid",a),("lala",g)):
        if b in s:
            m=s[b][1];print(n,b,s[b][0]);print(m, "inv t",np.linalg.inv(m)[:3,3] if abs(np.linalg.det(m))>1e-9 else None, np.linalg.inv(m)[3,:3])
