"""sheet(out, src, tile, crop(top,bottom), cols, labels)"""
from PIL import Image,ImageDraw,ImageFont
def sheet(out,src,S,top,bot,cols,labels):
    im=Image.open(src).convert("RGB");f=ImageFont.truetype("arialbd.ttf",24);h=S-top-bot+34;o=Image.new("RGB",(S*cols,len(labels)*h),(245,245,245))
    for i,t in enumerate(labels):
        o.paste(im.crop((0,i*S+top,S*cols,i*S+S-bot)),(0,i*h+34));ImageDraw.Draw(o).text((12,i*h+4),t,font=f,fill=(20,20,20))
    o.save(out)
