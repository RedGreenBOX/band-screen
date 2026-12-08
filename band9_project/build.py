from pathlib import Path
import struct as S, itertools, xml.etree.ElementTree as ET, hashlib, json
from PIL import Image, ImageDraw, ImageFont
P=Path(__file__).resolve().parent; A=P/'images'; A.mkdir(exist_ok=True)
W,H=192,490
ID='926120901'; TITLE='Минимализм RU'
# Reference: https://github.com/brigealong/miband9-face-packer (MIT), Band 9 v2 layout.
# Metric IDs: https://4pda.to/forum/index.php?showtopic=1092172&st=180
WHITE='#f6f7fa'; GRAY='#b6bec8'; BLUE='#9bdcff'; GREEN='#a0f66c'; BLACK='#000000'
F='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; B='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def font(n,b=False): return ImageFont.truetype(B if b else F,n)
def im(w,h): return Image.new('RGBA',(w,h),(0,0,0,255))
def text(d,xy,t,n,color=WHITE,b=False): d.text(xy,t,font=font(n,b),fill=color,anchor='mm')
def save(n,pic): pic.save(A/(n+'.png')); return n+'.png'
root=ET.Element('FaceProject',DeviceType='366',Id=ID); screen=ET.SubElement(root,'Screen',Title=TITLE,Bitmap='preview.png')
items=[]; preview=im(W,H)
def widget(name,kind,x,y,files,src=None,values=None,digits=0,blank=0,align=0,demo=None):
    paths=tuple(files); pic=Image.open(A/paths[0]); w,h=pic.size
    attrs=dict(Name=name,Shape=str({'image':30,'list':31,'num':32}[kind]),X=str(x),Y=str(y),Width=str(w*(digits if kind=='num' else 1)),Height=str(h),Alpha='255',Visible_Src='0')
    if kind=='image': attrs['Bitmap']=paths[0]
    elif kind=='list': attrs.update(BitmapList='|'.join(f'({v}):{f}' for v,f in zip(values,paths)),Index_Src=src)
    else: attrs.update(BitmapList='|'.join(paths),Value_Src=src,Digits=str(digits),Alignment=str(align),Blanking=str(blank),Spacing='0')
    ET.SubElement(screen,'Widget',**attrs); items.append(dict(name=name,kind=kind,x=x,y=y,files=paths,src=src,values=values,digits=digits,blank=blank,align=align,w=w,h=h))
    if kind=='image': preview.alpha_composite(pic,(x,y))
    elif kind=='list': preview.alpha_composite(Image.open(A/paths[values.index(demo)]),(x,y))
    else:
        t=str(demo); dx=(digits-len(t))*w; start=x+(dx//2 if align==1 else dx if align==2 else 0)
        for j,c in enumerate(t): preview.alpha_composite(Image.open(A/paths[10 if c=='-' else int(c)]),(start+j*w,y))
bg=im(W,H); d=ImageDraw.Draw(bg)
d.ellipse((93,208,99,214),fill=WHITE); d.ellipse((93,235,99,241),fill=WHITE)
for x in (74,118): d.line((x+3,276,x-3,294),fill=GRAY,width=2)
d.rounded_rectangle((14,284,32,286),radius=1,fill='#309be8'); d.rounded_rectangle((160,284,178,286),radius=1,fill='#309be8')
text(d,(96,325),'Погода',16,GRAY)
text(d,(119,410),'°C',21)
widget('background','image',0,0,[save('background',bg)])
bat=[]
for n in range(101):
    q=im(144,51); a=ImageDraw.Draw(q); label='Заряд '; val=f'{n}%'; f=font(18,True); l=a.textlength(label,font=f); r=a.textlength(val,font=f); x=(144-l-r)/2
    color='#ff6363' if n<=15 else '#f7cb58' if n<=30 else GREEN
    a.text((x,4),label,font=f,fill=WHITE); a.text((x+l,4),val,font=f,fill=color)
    a.rounded_rectangle((0,35,143,45),radius=5,fill='#24282c')
    filled=round(144*n/100)
    if filled:
        if filled<10: a.rectangle((0,37,filled-1,43),fill=color)
        else: a.rounded_rectangle((0,35,filled-1,45),radius=5,fill=color)
    bat.append(save(f'battery_{n:03}',q))
widget('battery','list',24,64,bat,'0841',list(range(101)),demo=78)
def digits(name,w,h,gw,gh,color,bold):
    arr=[]; f=font(100,bold)
    for i,c in enumerate('0123456789-'):
        mask=Image.new('L',(150,150)); dr=ImageDraw.Draw(mask); dr.text((75,75),c,font=f,fill=255,anchor='mm'); box=mask.getbbox(); crop=mask.crop(box)
        actualw=round(gw*crop.width/64) if c=='1' else gw if c!='-' else round(gw*.7)
        actualw=min(gw,max(2,actualw)); actualh=gh if c!='-' else max(2,round(gh*.11))
        crop=crop.resize((actualw,actualh),Image.Resampling.LANCZOS); q=im(w,h); q.paste(color,((w-actualw)//2,(h-actualh)//2),crop); arr.append(save(f'{name}_{i}',q))
    return arr
t=digits('time',39,78,35,66,WHITE,True)
widget('hours','num',10,185,t,'0811',digits=2,demo='12')
widget('minutes','num',104,185,t,'1011',digits=2,demo='45')
date=digits('date',17,27,13,20,GRAY,False)
widget('day','num',37,272,date,'1812',digits=2,demo='09')
widget('month','num',79,272,date,'1012',digits=2,demo='12')
widget('year_tens','num',123,272,date,'0A12',digits=1,demo='2')
widget('year_ones','num',140,272,date,'0912',digits=1,demo='6')
weather={0:'clear',1:'cloud',2:'overcast',3:'rain',4:'storm',5:'storm',6:'sleet',7:'rain',8:'rain',9:'rain',10:'rain',11:'rain',12:'rain',13:'snow',14:'snow',15:'snow',16:'snow',17:'snow',18:'fog',19:'sleet',20:'dust',21:'rain',22:'rain',23:'rain',24:'rain',25:'rain',26:'snow',27:'snow',28:'snow',29:'dust',30:'dust',31:'dust',32:'fog',33:'snow',49:'fog',53:'haze',54:'haze',55:'haze',56:'haze',57:'fog',58:'fog',99:'none',301:'rain'}
labels={'clear':'Ясно','cloud':'Облачно','overcast':'Пасмурно','rain':'Дождь','storm':'Гроза','sleet':'Мокрый снег','snow':'Снег','fog':'Туман','dust':'Пыль','haze':'Дымка','none':'Нет данных'}
def weatherpic(k):
    q=im(152,92); a=ImageDraw.Draw(q); C=BLUE; cx=76
    def line(points,color=C,width=2): a.line(points,fill=color,width=width,joint='curve')
    def sun(cx,cy,r):
        import math
        a.ellipse((cx-r,cy-r,cx+r,cy+r),outline='#f4ce79',width=2)
        for j in range(8):
            v=j*math.pi/4; line([(round(cx+(r+4)*math.cos(v)),round(cy+(r+4)*math.sin(v))),(round(cx+(r+9)*math.cos(v)),round(cy+(r+9)*math.sin(v)))],'#f4ce79')
    def cloud():
        for box in ((45,22,71,48),(60,10,89,48),(81,20,104,48),(45,32,104,49)): a.rounded_rectangle(box,radius=12,fill=C)
        for box in ((47,24,69,46),(62,12,87,46),(83,22,102,46),(47,34,102,47)): a.rounded_rectangle(box,radius=10,fill=BLACK)
    if k=='clear': sun(76,29,14)
    elif k=='none': text(a,(76,31),'—',32,GRAY)
    else:
        cloud()
        if k in ('rain','sleet','storm'):
            for x in (62,76,90): line([(x,52),(x-4,61)])
        if k in ('snow','sleet'):
            for x in (58,76,94):
                y=58
                for dx,dy in ((0,4),(4,2),(4,-2)): line([(x-dx,y-dy),(x+dx,y+dy)])
        if k=='storm': line([(78,48),(72,56),(80,56),(74,65)],'#f4ce79',3)
        if k in ('fog','dust','haze'):
            for y in (54,60): line([(52,y),(100,y)],GRAY)
    text(a,(76,79),labels[k],17,WHITE)
    return q
files=[]; vals=[]
for code,k in sorted(weather.items()): files.append(save(f'weather_{code}',weatherpic(k))); vals.append(code)
widget('weather','list',20,333,files,'3031',vals,demo=14)
d.rectangle((103,396,136,424),fill=BLACK); text(d,(122,445),'°C',21)
save('background',bg)
text(ImageDraw.Draw(preview),(122,445),'°C',21)
temp=digits('temp',16,29,13,21,WHITE,False)
widget('temperature','num',56,430,temp,'2031',digits=3,blank=1,align=2,demo='3')
preview.save(A/'preview.png'); ET.indent(root); ET.ElementTree(root).write(P/'MinimalRU.fprj',encoding='utf-8',xml_declaration=True)
def frame(path):
    q=Image.open(A/path).convert('RGBA'); raw=[S.pack('<HB',(r*31//255<<11)|(g*63//255<<5)|(b*31//255),a) for r,g,b,a in q.getdata()]; out=bytearray(b'\xe0\x21\xa5\x5a'+S.pack('<I',len(raw)*3*16+3))
    for px,group in itertools.groupby(raw):
        n=sum(1 for _ in group)
        while n:
            k=min(n,127); out.append(k if k>1 else 129); out+=px; n-=k
    return bytes(out)
def resource(paths,islist):
    w,h=Image.open(A/paths[0]).size; fs=[frame(p) for p in paths]; total=sum(map(len,fs))
    if islist: return S.pack('<BBBBHHI',6,len(fs),4,0,w,h,total)+S.pack('<'+'I'*len(fs),*map(len,fs))+b''.join(fs)
    return S.pack('<BBBBHHI',6,4,0,0,w,h,total)+fs[0]
def pack():
    data=bytearray(256); data[:4]=bytes.fromhex('5aa53412'); S.pack_into('<I',data,16,2048); data[28]=1; data[40:49]=ID.encode(); title=TITLE.encode(); data[104:104+len(title)]=title
    groups={0:[],2:[],3:[],7:[]}; res={}
    for i,t in enumerate(items):
        paths=t['files']; kind=t['kind']; bucket=2 if kind=='image' else 3
        key=(bucket,paths)
        if key not in res:
            rid=(bucket<<24)|len(groups[bucket]); res[key]=rid; groups[bucket].append((rid,resource(paths,bucket==3)))
        rid=res[key]; x=t['x']; y=t['y']; target=rid
        if kind!='image':
            target=(7<<24)|len(groups[7]); src=bytes.fromhex(t['src']); body=bytearray(20 if kind=='num' else 16+4*len(t['values'])); body[:2]=src; S.pack_into('<I',body,8,rid)
            if kind=='num':
                body[2]=t['digits']; body[3]=0x10|({0:1,1:2,2:0}[t['align']])|(4 if not t['blank'] else 0); extent=t['w']*t['digits']; x+=extent//2 if t['align']==1 else extent if t['align']==2 else 0
            else:
                body[3]=0x20; S.pack_into('<I',body,12,512)
                for j,v in enumerate(t['values']): S.pack_into('<i',body,16+j*4,v)
            groups[7].append((target,bytes(body)))
        groups[0].append((i,S.pack('<IhhII',target,x,y,0,0)))
    offsets={}
    for k in range(10):
        g=groups.get(k,[]); offsets[k]=len(data); S.pack_into('<II',data,176+8*k,len(g),len(data)); data.extend(bytes(16*len(g)))
    def alloc(payload):
        pos=len(data); data.extend(payload); data.extend(bytes((-len(data))%4)); return pos
    for k in (0,7,2,3):
        for j,(rid,payload) in enumerate(groups[k]):
            pos=alloc(payload); S.pack_into('<IIII',data,offsets[k]+16*j,rid,0,pos,len(payload))
    pos=alloc(resource(('preview.png',),False)); S.pack_into('<I',data,32,pos); S.pack_into('<I',data,172,pos)
    return bytes(data)
def validate(data):
    assert data[:4]==bytes.fromhex('5aa53412') and data[28]==1 and data[40:49].decode().isdigit()
    regions=[(0,256)]; tables={}; refs=set(); links=[]; frame_count=0
    def region(p,n):
        assert p%4==0 and p>=256 and p+n<=len(data)
        if n: regions.append((p,p+n))
    def checkres(p,n,islist):
        nonlocal frame_count
        fmt,count,comp,z,w,h,total=S.unpack_from('<BBBBHHI',data,p); assert fmt==6 and z==0 and 0<w<=192 and 0<h<=490
        if islist:
            assert comp==4 and count>0; sizes=S.unpack_from('<'+'I'*count,data,p+12); p0=p+12+4*count
        else:
            assert count==4 and comp==0; sizes=[total]; p0=p+12
        assert sum(sizes)==total and p0+total==p+n
        for size in sizes:
            f=data[p0:p0+size]; p0+=size; assert f[:4]==bytes.fromhex('e021a55a') and S.unpack_from('<I',f,4)[0]==w*h*48+3
            i=8; decoded=0
            while i<len(f):
                tag=f[i]; i+=1; k=tag&127; assert k; i+=3*k if tag&128 else 3; decoded+=k
            assert i==len(f) and decoded==w*h; frame_count+=1
    for k in range(10):
        n,p=S.unpack_from('<II',data,176+8*k); region(p,n*16); tables[k]=n
        for j in range(n):
            rid,z,off,size=S.unpack_from('<IIII',data,p+16*j); assert not z; region(off,size)
            if k: refs.add(rid); assert rid>>24==k
            if k==0: assert size==16; links.append(S.unpack_from('<I',data,off)[0])
            elif k==7:
                links.append(S.unpack_from('<I',data,off+8)[0]); typ=data[off+3]>>4; assert typ in (1,2)
                if typ==1: assert size==20
                else: assert (size-16)%4==0 and S.unpack_from('<I',data,off+12)[0]==512
            elif k in (2,3): checkres(off,size,k==3)
    assert all(r in refs for r in links)
    pr=S.unpack_from('<I',data,32)[0]; assert pr==S.unpack_from('<I',data,172)[0] and S.unpack_from('<HH',data,pr+4)==(192,490); n=12+S.unpack_from('<I',data,pr+8)[0]; region(pr,n); checkres(pr,n,False)
    end=0
    for a,b in sorted(regions): assert a>=end and not any(data[end:a]); end=b
    assert len(data)-end<=3 and not any(data[end:]); return {'structural_validation':'PASS','resolution':[192,490],'device_type_target':366,'tables':tables,'frames_decoded':frame_count,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'physical_device_test':'NOT_TESTED'}
if __name__=='__main__':
    data=pack(); result=validate(data); (P.parent/'MinimalRU_Band9_v0.1.bin').write_bytes(data); (P/'validation.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
