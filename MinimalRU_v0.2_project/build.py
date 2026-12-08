"""Pack the two Band 9 screens, preserving the v0.1 pixel codec and widget bindings."""
from pathlib import Path
import struct as S, itertools, xml.etree.ElementTree as ET, hashlib, json
from PIL import Image
P=Path(__file__).resolve().parent
ID='926120902'
TITLE='Минимализм RU Blue'
def frame(path):
    q=Image.open(path).convert('RGBA'); raw=[S.pack('<HB',(r*31//255<<11)|(g*63//255<<5)|(b*31//255),a) for r,g,b,a in q.getdata()]; out=bytearray(b'\xe0\x21\xa5\x5a'+S.pack('<I',len(raw)*48+3))
    for px,group in itertools.groupby(raw):
        n=sum(1 for _ in group)
        while n:
            k=min(n,127); out.append(k if k>1 else 129); out+=px; n-=k
    return bytes(out)
def resource(paths,islist):
    w,h=Image.open(paths[0]).size; fs=[frame(p) for p in paths]; total=sum(map(len,fs))
    assert all(Image.open(p).size==(w,h) for p in paths)
    if islist: return S.pack('<BBBBHHI',6,len(fs),4,0,w,h,total)+S.pack('<'+'I'*len(fs),*map(len,fs))+b''.join(fs)
    return S.pack('<BBBBHHI',6,4,0,0,w,h,total)+fs[0]
def groups_for(project,ids):
    s=ET.parse(project).getroot().find('Screen'); a=project.parent/'images'; groups={0:[],2:[],3:[],7:[]}; res={}
    def ident(k):
        rid=(k<<24)|ids[k]; ids[k]+=1; return rid
    for i,w in enumerate(s):
        t=w.attrib; kind=int(t['Shape']); x,y=int(t['X']),int(t['Y']); vals=[]
        if kind==30: paths=(a/t['Bitmap'],)
        elif kind==31:
            entries=[e.split(':',1) for e in t['BitmapList'].split('|')]; vals=[int(v.strip('()')) for v,f in entries]; paths=tuple(a/f for v,f in entries)
        else: assert kind==32; paths=tuple(a/f for f in t['BitmapList'].split('|'))
        bucket=2 if kind==30 else 3; key=(bucket,paths)
        if key not in res:
            rid=ident(bucket); res[key]=rid; groups[bucket].append((rid,resource(paths,bucket==3)))
        rid=res[key]; target=rid
        if kind!=30:
            target=ident(7); body=bytearray(20 if kind==32 else 16+4*len(vals)); body[:2]=bytes.fromhex(t['Value_Src'] if kind==32 else t['Index_Src']); S.pack_into('<I',body,8,rid)
            if kind==32:
                digits,align,blank=map(int,(t['Digits'],t['Alignment'],t['Blanking'])); body[2]=digits; body[3]=0x10|({0:1,1:2,2:0}[align])|(4 if not blank else 0); extent=Image.open(paths[0]).width*digits; x+=extent//2 if align==1 else extent if align==2 else 0
            else:
                body[3]=0x20; S.pack_into('<I',body,12,512)
                for j,v in enumerate(vals): S.pack_into('<i',body,16+j*4,v)
            groups[7].append((target,bytes(body)))
        groups[0].append((i,S.pack('<IhhII',target,x,y,0,0)))
    return groups
def pack():
    data=bytearray(168+88*2); data[:4]=bytes.fromhex('5aa53412'); S.pack_into('<I',data,16,2048); data[28]=2; data[30]=4; data[40:49]=ID.encode(); title=TITLE.encode(); data[104:104+len(title)]=title
    ids={2:0,3:0,7:0}; faces=[groups_for(p,ids) for p in (P/'MinimalRU.fprj',P/'AOD/AOD.fprj')]; offsets=[]
    for fi,groups in enumerate(faces):
        h=168+88*fi; S.pack_into('<I',data,h+4,0xffffffff); off={}
        for k in range(10):
            g=groups.get(k,[]); off[k]=len(data); S.pack_into('<II',data,h+8+8*k,len(g),len(data)); data.extend(bytes(16*len(g)))
        offsets.append(off)
    def alloc(payload):
        pos=len(data); data.extend(payload); data.extend(bytes((-len(data))%4)); return pos
    for groups,off in zip(faces,offsets):
        for k in (0,7,2,3):
            for j,(rid,payload) in enumerate(groups[k]):
                pos=alloc(payload); S.pack_into('<IIII',data,off[k]+16*j,rid,0,pos,len(payload))
    pos=alloc(resource((P/'images/preview.png',),False)); S.pack_into('<I',data,32,pos); S.pack_into('<I',data,172,pos)
    return bytes(data)
def validate(data):
    assert data[:4]==bytes.fromhex('5aa53412') and data[28]==2 and data[30]==4 and data[40:49].decode().isdigit() and S.unpack_from('<I',data,260)[0]==0xffffffff
    regions=[(0,344)]; frame_count=0; report=[]; global_refs=set()
    def region(p,n):
        assert p%4==0 and p>=344 and p+n<=len(data)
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
    for fi in range(2):
        h=168+fi*88; refs=set(); links=[]; tables={}; sources=[]
        for k in range(10):
            n,p=S.unpack_from('<II',data,h+8+8*k); region(p,n*16); tables[k]=n
            for j in range(n):
                rid,z,off,size=S.unpack_from('<IIII',data,p+16*j); assert not z; region(off,size)
                if k: assert rid not in global_refs and rid>>24==k; refs.add(rid); global_refs.add(rid)
                if k==0: assert size==16; links.append(S.unpack_from('<I',data,off)[0])
                elif k==7:
                    sources.append(data[off:off+2].hex()); links.append(S.unpack_from('<I',data,off+8)[0]); typ=data[off+3]>>4; assert typ in (1,2)
                    if typ==1: assert size==20
                    else: assert (size-16)%4==0 and S.unpack_from('<I',data,off+12)[0]==512
                elif k in (2,3): checkres(off,size,k==3)
        assert all(r in refs for r in links)
        if fi==1: assert set(sources)=={'0811','1011','1812','1012','0a12','0912'} and tables[0]==7 and tables[7]==6
        report.append({'screen':'AOD' if fi else 'main','tables':tables,'sources':sources})
    pr=S.unpack_from('<I',data,32)[0]; assert pr==S.unpack_from('<I',data,172)[0] and S.unpack_from('<HH',data,pr+4)==(192,490); n=12+S.unpack_from('<I',data,pr+8)[0]; region(pr,n); checkres(pr,n,False)
    end=0
    for a,b in sorted(regions): assert a>=end and not any(data[end:a]); end=b
    assert len(data)-end<=3 and not any(data[end:]); return {'structural_validation':'PASS','resolution':[192,490],'device_type_target':366,'screens':report,'frames_decoded':frame_count,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'physical_device_test':'NOT_TESTED'}
if __name__=='__main__':
    data=pack(); result=validate(data); (P/'MinimalRU_Band9_v0.2.bin').write_bytes(data); (P/'validation.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
