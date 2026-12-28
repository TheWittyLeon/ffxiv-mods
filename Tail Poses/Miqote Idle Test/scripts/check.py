import sys; sys.path.insert(0,'scripts'); from fk import *
def report(a,label):
    b,p,ref=refpose('work/skl.xml'); W=world(mat(a),p); ix=b.index; print('==',label,a.shape)
    print(' loop: first/last local max diff %.2e, model-space %.4f mm'%(np.minimum(abs(a[0]-a[-1]),abs(a[0]+a[-1])).max(),1000*np.linalg.norm(W[0,:,:3,3]-W[-1,:,:3,3],axis=1).max()))
    P=W[:,:,:3,3]; per=P[:-1]; vel=np.roll(per,-1,0)-per; acc=np.roll(vel,-1,0)-vel; j=np.linalg.norm(acc,axis=2).max(1)
    print(' acceleration mm/frame^2: at the wrap %.3f, max elsewhere %.3f'%(1000*max(j[-1],j[-2],j[0]),1000*j[1:-2].max()))
    for n in('j_asi_d_l','j_asi_e_l','j_asi_d_r','j_asi_e_r'):
        i=ix(n); R=W[:,i,:3,:3]; an=np.degrees(np.arccos(np.clip((np.einsum('fij,ij->f',R,R[0])-1)/2,-1,1))).max(); print('  %s drift %.4f mm, turn %.4f deg'%(n,1000*np.linalg.norm(P[:,i]-P[0,i],axis=1).max(),an))
    for n in['n_sippo_'+c for c in'abcde']:
        q=a[:,ix(n),3:7]; q=q/np.linalg.norm(q,axis=1)[:,None]; r=np.degrees(2*np.arccos(np.clip(abs(q@q.T),0,1).min())); print('  %s local range %.1f deg, travel mm %s'%(n,r,np.round(1000*np.ptp(P[:,ix(n)],axis=0),0)))
    for n in('n_hara','j_kao','j_te_l','j_te_r'): print('  ',n,'travel mm',np.round(1000*np.ptp(P[:,ix(n)],axis=0),1))
    for s in'lr':
        A,C,D=[P[:,ix(f'j_asi_{c}_{s}')] for c in'acd']; u=A-C;v=D-C; k=np.degrees(np.arccos((u*v).sum(1)/np.linalg.norm(u,axis=1)/np.linalg.norm(v,axis=1))); print('   knee',s,'%.1f..%.1f deg'%(k.min(),k.max()))
if __name__=='__main__': report(np.load(sys.argv[1]),sys.argv[1])
