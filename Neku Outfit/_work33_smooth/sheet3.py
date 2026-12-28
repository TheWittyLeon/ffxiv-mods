import sys
from PIL import Image
S=sys.argv[1]
for w in('miqote','lalafell'):
    n=('idle','armsdown','legup','sitting','running');a=Image.open(f'{S}/p_{w}_idle.png').size;k=1200/a[0];h=int(a[1]*k);o=Image.new('RGB',(3600,2*h))
    for i,x in enumerate(n):o.paste(Image.open(f'{S}/p_{w}_{x}.png').convert('RGB').resize((1200,h)),(1200*(i%3),h*(i//3)))
    o.save(f'{S}/poses_{w}.png')
