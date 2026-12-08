from pathlib import Path
import math, xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont
import numpy as np
base=Path(__file__).resolve().parent; old=base/'band9_project'; p=base/'MinimalRU_v0.2_project'; p.mkdir(exist_ok=True); a=p/'images'; a.mkdir(exist_ok=True); ao=p/'AOD'; aa=ao/'images'; aa.mkdir(parents=True,exist_ok=True)
r=ET.parse(old/'MinimalRU.fprj'); root=r.getroot(); root.set('Id','926120902'); screen=root.find('Screen'); screen.set('Title','Минимализм RU Blue')
y,x=np.mgrid[0:490,0:192]; t=x/191
c1=27+77*t+14*np.sin(t*2.7); c2=414-57*t+22*np.sin(t*3.1); c3=403+66*t-12*np.sin(t*3.1)
g=lambda c,s: np.exp(-((y-c)/s)**2)
f=(.65*g(c1,17)+.45*g(c1,3)+.80*g(c2,18)+.38*g(c2,2.4)+.48*g(c3,20)+.28*g(c3,2.8))
f*=1-.88*np.exp(-((y-235)/75)**4)
arr=np.zeros((490,192,4),dtype=np.uint8); arr[:,:,0]=np.minimum(12,2+5*f); arr[:,:,1]=np.minimum(38,5+23*f); arr[:,:,2]=np.minimum(65,13+45*f); arr[:,:,3]=255
bg=Image.fromarray(arr); original=Image.open(old/'images/background.png').convert('RGBA')
def transparent(q):
    z=np.array(q.convert('RGBA')).astype(np.float32); rgb=z[:,:,:3]; alpha=np.max(rgb,axis=2)/255
    z[:,:,:3]=np.divide(rgb,alpha[:,:,None],out=np.zeros_like(rgb),where=alpha[:,:,None]>0); z[:,:,3]=np.round(alpha*255); return Image.fromarray(np.uint8(np.clip(z,0,255)))
bg.alpha_composite(transparent(original)); bg.save(a/'background.png')
for src in (old/'images').glob('*.png'):
    if src.name not in ('background.png','preview.png'): transparent(Image.open(src)).save(a/src.name)
ar=ET.Element('FaceProject',DeviceType='366',Id='926120902'); asc=ET.SubElement(ar,'Screen',Title='AOD',Bitmap='preview.png')
ab=Image.new('RGBA',(192,490),(0,0,0,255)); d=ImageDraw.Draw(ab); d.ellipse((93,208,99,214),fill='#747b86'); d.ellipse((93,235,99,241),fill='#747b86')
for xx in (74,118): d.line((xx+3,276,xx-3,294),fill='#626b76',width=2)
ab.save(aa/'background.png')
keep={'background','hours','minutes','day','month','year_tens','year_ones'}
for w in screen:
    if w.get('Name') in keep: ET.SubElement(asc,'Widget',**w.attrib)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',100)
for i,c in enumerate('0123456789-'):
    mask=Image.new('L',(150,150)); ImageDraw.Draw(mask).text((75,75),c,font=font,fill=255,anchor='mm'); mask=mask.crop(mask.getbbox()); gw=29 if c!='1' else 24; gh=58 if c!='-' else 6; mask=mask.resize((gw,gh),Image.Resampling.LANCZOS); q=Image.new('RGBA',(39,78),(0,0,0,255)); q.paste('#949ba4',((39-gw)//2,(78-gh)//2),mask); q.save(aa/f'time_{i}.png')
    src=Image.open(old/'images'/f'date_{i}.png').convert('RGBA'); z=np.array(src); z[:,:,:3]=(z[:,:,:3].astype(float)*.57).astype('uint8'); Image.fromarray(z).save(aa/f'date_{i}.png')
for tree,path in ((r,p/'MinimalRU.fprj'),(ET.ElementTree(ar),ao/'AOD.fprj')): ET.indent(tree); tree.write(path,encoding='utf-8',xml_declaration=True)
def preview(s,folder):
    im=Image.new('RGBA',(192,490),(0,0,0,255)); vals={'battery':78,'hours':'12','minutes':'45','day':'09','month':'12','year_tens':'2','year_ones':'6','weather':14,'temperature':'3'}
    for w in s:
        v=w.attrib; x,y=int(v['X']),int(v['Y']); kind=int(v['Shape']); name=v['Name']
        if kind==30: im.alpha_composite(Image.open(folder/v['Bitmap']),(x,y))
        elif kind==31:
            fs=dict(k.split(':',1) for k in v['BitmapList'].split('|')); im.alpha_composite(Image.open(folder/fs[f'({vals[name]})']),(x,y))
        else:
            fs=v['BitmapList'].split('|'); t=vals[name]; gw=Image.open(folder/fs[0]).width; align=int(v['Alignment']); dx=(int(v['Digits'])-len(t))*gw; x+=dx if align==2 else dx//2 if align==1 else 0
            for j,c in enumerate(t): im.alpha_composite(Image.open(folder/fs[int(c) if c!='-' else 10]),(x+j*gw,y))
    im.save(folder/'preview.png'); return im
m=preview(screen,a); n=preview(asc,aa)
m.save(base/'MinimalRU_v0.2_preview.png'); n.save(base/'MinimalRU_v0.2_AOD.png'); print('AOD lit fraction',np.mean(np.max(np.array(n)[:,:,:3],axis=2)>0))
