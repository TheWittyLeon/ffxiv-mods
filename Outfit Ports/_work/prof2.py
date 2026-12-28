from geo import *
np.set_printoptions(precision=3,suppress=True)
def prof(g,ys,h):
    P=g["P"][g["P"][:,0]>-1e-4]
    for y in ys:
        q=P[abs(P[:,1]-y)<h]
        if len(q)>3:print("  y %.3f n%4d x %.3f..%.3f  z %.3f..%.3f"%(y,len(q),q[:,0].min(),q[:,0].max(),q[:,2].min(),q[:,2].max()))
print("TBSE");prof(load("body/tbse_c0101e0000_dwn.db"),[.15,.3,.4,.5,.6,.7,.8,.84,.88,.92,.96,1,1.04,1.08,1.1],.015)
for c in("c1101","c1201"):print(c);prof(load(f"body/flux_{c}e0000_dwn.db"),[.06,.1,.14,.18,.22,.26,.28,.3,.32,.34,.36,.38,.4,.42,.44,.45],.007)
print("vanilla lala slacks");prof(load("kiryu/c1101e0809_dwn.db"),[.03,.05,.1,.15,.2,.25,.3,.35,.4,.42,.44,.45],.01)
print("flux top bottom");prof(load("body/flux_c1101e0000_top.db",[1]),[.42,.43,.44,.45,.47,.5],.006)
