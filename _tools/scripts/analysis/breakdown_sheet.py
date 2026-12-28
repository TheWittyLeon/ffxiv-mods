from PIL import Image, ImageDraw, ImageFont, ImageOps
A='E:/custom14mods/Cat Ears Flux/_work/toshio/an/'; F='E:/custom14mods/_downloads/fbx/'
f=ImageFont.truetype('arial.ttf',24)
def ch(p,i,size):
    im=Image.open(p).convert('RGBA'); c=im.split()[i]; return c.convert('RGB').resize(size)
def sheet(tiles, cols, T, out):
    rows=(len(tiles)+cols-1)//cols; img=Image.new('RGB',(cols*T[0],rows*(T[1]+40)),(40,42,46)); d=ImageDraw.Draw(img)
    for k,(im,lab) in enumerate(tiles):
        x=(k%cols)*T[0]; y=(k//cols)*(T[1]+40); img.paste(im.resize(T),(x,y+40)); d.text((x+10,y+8),lab,fill=(235,235,235),font=f)
    img.save(out)
T=(500,500)
ear=[(Image.open(A+'viz_ear_cards_front.png').convert('RGB'),'1 Ear: 20 fur cards, front'),
     (Image.open(A+'viz_ear_cards_side.png').convert('RGB'),'2 Ear cards, side (layered)'),
     (Image.open(A+'viz_ear_weights.png').convert('RGB'),'3 Weights: blue head, red ear bone'),
     (ch(F+'toshio_norm.png',3,(1000,500)).crop((593*1000//1024*0+0,0,1000,500)),'4 Fur atlas: norm alpha (cut-out)'),
     (ch(F+'toshio_norm.png',2,(1000,500)),'5 norm blue: highlight-colour mask'),
     (ch(F+'toshio_mask.png',3,(1000,500)),'6 mask alpha: fur shading')]
sheet(ear,3,T,A+'breakdown_ears.png')
tail=[(Image.open(A+'viz_tail_pieces.png').convert('RGB'),'1 Tail: 34 pieces (32 clumps + core)'),
      (Image.open(A+'viz_tail_weights.png').convert('RGB'),'2 Weights: waist > sippo a..e'),
      (ch(A+'tail_n_default.png',3,(500,500)),'3 norm alpha: fur cut-out'),
      (ch(A+'tail_n_solid.png',2,(500,500)),'4 norm blue, "solid colour"'),
      (ch(A+'tail_n_tiger.png',2,(500,500)),'5 norm blue, "tiger stripes"'),
      (ch(A+'tail_n_leopard.png',2,(500,500)),'6 norm blue, "leopard spots"')]
sheet(tail,3,T,A+'breakdown_tail.png')
