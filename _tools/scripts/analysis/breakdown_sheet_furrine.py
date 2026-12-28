exec(open('comp.py').read().split("T=(500,500)")[0])
W='E:/custom14mods/Cat Ears Flux/_work/furrine/'
T=(500,500)
def im(n): return Image.open(W+n).convert('RGB')
tiles=[(im('viz_fluffy_default.png'),'1 Fluffy, default pattern'),(im('viz_fluffy_tiger.png'),'2 Fluffy, tiger pattern'),
 (im('viz_thin_default.png'),'3 Thin shape'),(im('viz_bigtip_default.png'),'4 Thin with big tip'),
 (im('viz_fluffy_pieces.png'),'5 Pieces: core + 20 fur cards'),(im('viz_fluffy_weights.png'),'6 Weights: waist > sippo a..e'),
 (ch(W+'v01_c0701t0001_etc_c_n.png',3,(500,500)),'7 Card texture alpha (fur cut-out)'),(ch(W+'tiger_c_n.png',2,(500,500)),'8 Card blue: tiger highlight mask'),
 (ch(W+'v01_c0701t0001_etc_b_n.png',2,(500,500)),'9 Core blue: highlight mask')]
sheet(tiles,3,T,W+'breakdown_furrine.png')
