#!/usr/bin/env python3
"""Reel engine. python reel.py <plan.json> [--still t1,t2,...]
Vystup: <out>/nahled.mp4 (nahled), <out>/resolve/{zaklad_log,grafika_alpha}.mov + audio stopy.
Vse v souradnicich 1080x1920. Popis planu je ve STYL.md."""
import sys,json,os,subprocess,hashlib,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import luxe
import zlib
import numpy as np,cv2,skia,soundfile as sf
import uharfbuzz as hb
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import zvuk
from cesty import HERE,RVM,RVM_VAHY,font_soubor,utf8,zarizeni; utf8()
W,H,FPS=1080,1920,25; SS=10; SR=48000
# svisle prechody (nahore -> dole); sklo = pruhledny barevny text, pod kterym je videt zaber (AARRGGBB)
PAL={'bila':[0xFFFFFFFF]*3,'zluta':[0xFFFFA600,0xFFFFB200,0xFFFFEE00,0xFFFFC400,0xFFFF9E00],'ruzova':[0xFFFF9CF0,0xFFFB4FD6,0xFFD91FB4],
 'sklo':[0x6412A0C8,0xA070E8FA,0x5430B4D4,0xB8D2FBFF,0x640C8CB8],'sklo_teple':[0x5AF0503A,0xA0FFA870,0x54E0603C,0xB8FFDCC0,0x50D84038]}
class _Pal(dict):
    def __missing__(k,n):  # vlastni barva '#RRGGBB' nebo pruhledna 'sklo#RRGGBB'
        h=n[-6:]; c=[int(h[i:i+2],16) for i in(0,2,4)]; m=lambda f,a=255:(a<<24)|sum(int(min(255,max(0,v+(f*(255-v) if f>0 else f*v))))<<s for v,s in zip(c,(16,8,0)))
        if n.startswith('plna'): return [m(0)]*2  # plna barva bez prechodu (karty)
        return [m(0,0x64),m(.45,0xA0),m(0,0x54),m(.75,0xB8),m(-.25,0x64)] if n.startswith('sklo') else [m(0),m(.1),m(.38),m(.1),m(-.12)]
PAL=_Pal(PAL)
def run(c): subprocess.run(c,check=True)
def obr(p): return skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(open(p,'rb').read()))  # i cesty s diakritikou
def clamp(x): return max(0.,min(1.,x))
def out5(x): return 1-(1-clamp(x))**5
def in4(x): return clamp(x)**4
def smooth(x): x=clamp(x); return x*x*x*(x*(6*x-15)+10)
# ---------- vstupy
def frames(path,s,n,w,h,fmt,dt,vf=''):
    p=subprocess.Popen(['ffmpeg','-v','error','-ss',f'{s:.4f}','-i',path,'-map','0:v:0','-frames:v',str(n),'-vf',f'{vf}scale={w}:{h}:flags=lanczos','-r',str(FPS),'-f','rawvideo','-pix_fmt',fmt,'-'],stdout=subprocess.PIPE)
    sz=w*h*3*np.dtype(dt).itemsize; last=None
    for _ in range(n):
        b=p.stdout.read(sz)
        if len(b)<sz:
            if last is None: raise SystemExit('nelze cist '+path)
            yield last; continue
        last=np.frombuffer(b,dt).reshape(h,w,3); yield last
    p.stdout.close(); p.wait()
_zd={}
def zdroj(path):
    """nativni prevzorkovani a bitova hloubka zdroje: dekodovat v puvodni velikosti (ne zvetsovat na 4K) a 8bit zdroj jako 8bit"""
    if path not in _zd:
        o=json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,pix_fmt','-of','json',path],capture_output=True,text=True).stdout)['streams'][0]
        q=max(1.,min(2.,min(o['width'],o['height'])/W)); hl=any(x in o.get('pix_fmt','') for x in('10','12','16'))
        _zd[path]=(q,'rgb48le' if hl else 'rgb24',np.uint16 if hl else np.uint8,65535. if hl else 255.)
    return _zd[path]
def matte(path,s,n,cache,uloz=True):
    """maska osoby; log se jen pro detekci zkontrastni"""
    k=hashlib.md5(f'{os.path.abspath(path)}{s}{n}{os.path.getmtime(path)}v1'.encode()).hexdigest()[:12]; f=f'{cache}/maska_{k}.npz'
    if uloz and os.path.exists(f): return np.load(f)['m']
    import torch; sys.path.insert(0,RVM); from model import MattingNetwork
    dev=zarizeni(torch); print('maska postavy na',dev,flush=True)
    m=MattingNetwork('resnet50').eval().to(dev); m.load_state_dict(torch.load(RVM_VAHY,map_location=dev))
    out=np.empty((n,H,W),np.uint8); rec=[None]*4; pre=min(12,int(s*FPS))
    with torch.no_grad():
        for i,fr in enumerate(frames(path,s-pre/FPS,n+pre,W,H,'rgb24',np.uint8,'normalize=smoothing=50:independence=0,eq=saturation=1.6,')):
            x=torch.from_numpy(fr.copy()).to(dev).float().div(255).permute(2,0,1)[None]
            _,a,*rec=m(x,*rec,0.35)
            if i>=pre: out[i-pre]=(a[0,0].clamp(0,1)*255).byte().cpu().numpy()
            if i%50==0: print(f'  maska {i}/{n+pre}',flush=True)
    if uloz: np.savez_compressed(f,m=out)
    return out
def maska(path,s,n,cache,need=None):
    """maska pro usek; pocita se jednou pro cely pouzity rozsah souboru (need = (od, do) vsech kusu z nej), dalsi strihy ho jen vyrezou"""
    import glob as _g
    k=hashlib.md5(f'{os.path.abspath(path)}{os.path.getmtime(path)}'.encode()).hexdigest()[:10]; f0,f1=round(s*FPS),round(s*FPS)+n
    for f in _g.glob(f'{cache}/maska_{k}_*.npz'):
        a,b=map(int,f[:-4].split('_')[-2:])
        if a<=f0 and f1<=b:
            if f not in _mk: _mk[f]=np.load(f)['m']
            return _mk[f][f0-a:f1-a]
    a,b=(round(need[0]*FPS),round(need[1]*FPS)) if need else (f0,f1); a=min(a,f0); b=max(b,f1)
    M=matte(path,a/FPS,b-a,cache,uloz=False); f=f'{cache}/maska_{k}_{a}_{b}.npz'; np.savez_compressed(f,m=M); _mk[f]=M
    return M[f0-a:f1-a]
_mk={}
class _Castecna:
    """bez plne masky: maska jen v usecich, kde ji prvek potrebuje (text za hlavou, samolepka, fokus); jinde None = postava nic neprekryva"""
    def __init__(s,c,useky,cache): s.c,s.u,s.cache,s.m=c,useky,cache,{}
    def __getitem__(s,j):
        for a,b in s.u:
            if a<=j<b:
                if (a,b) not in s.m: print(f'  maska jen pro usek {a/FPS:.2f}-{b/FPS:.2f} s klipu',flush=True); s.m[(a,b)]=maska(s.c['soubor'],s.c['od']+a/FPS,b-a,s.cache)
                return s.m[(a,b)][j-a]
        return None
def hlavy_oblicej(path,s,n,cache):
    """rychla nahrada masky: hlava podle detekce obliceje (OpenCV), stejny vystup jako heads()"""
    k=hashlib.md5(f'{os.path.abspath(path)}{s}{n}{os.path.getmtime(path)}obl1'.encode()).hexdigest()[:12]; f=f'{cache}/hlava_{k}.npy'
    if os.path.exists(f): return np.load(f)
    q=4; det=cv2.FaceDetectorYN.create(os.path.join(HERE,'modely','face_detection_yunet_2023mar.onnx'),'',(W//q,H//q),.6); t,x,u=[],[],[]  # YuNet (opencv_zoo, MIT)
    for i,fr in enumerate(frames(path,s,n,W//q,H//q,'rgb24',np.uint8)):
        if i%2: continue
        _,o=det.detect(np.ascontiguousarray(fr[...,::-1]))
        if o is not None and len(o):
            a,b,w,h=[float(v)*q for v in max(o,key=lambda r:r[2]*r[3])[:4]]; hw=w*1.15; t.append(i); x.append(a+w/2); u.append((b+1.05*h-1.5*hw,hw))  # brada = temeno + 1,5 sirky hlavy (jako u masky)
    if not t: print('!! obliceje nenalezeny',path); r=np.array([(W/2,400,145)]*n,float)
    else: i=np.arange(n); u=np.array(u); r=np.stack([np.interp(i,t,x),np.interp(i,t,u[:,0]),np.interp(i,t,u[:,1])],1)
    print(f'  hlava podle obliceje: {len(t)} detekci na {n} snimku',flush=True); np.save(f,r); return r
def heads(m):
    """na snimek: stred hlavy x, temeno y, sirka hlavy"""
    r=[]
    for a in m:
        rows=np.where((a>128).sum(1)>30)[0]; top=int(rows[0]) if len(rows) else 400; b=a[top+30:top+165]>128; n=b.sum(1); ok=n>20
        r.append((float(((b*np.arange(W)).sum(1)[ok]/n[ok]).mean()) if ok.any() else W/2,top,float(np.median(n[ok])) if ok.any() else 145))
    return np.array(r)
# ---------- grafika
_tf={}
def font(e):
    """Poppins primo ze souboru + HarfBuzz kvuli skutecnemu kerningu"""
    if e.get('pismo') in('script','anton','didot'): k={'script':'GreatVibes-Regular','anton':'Anton-Regular','didot':'PlayfairDisplay-Regular'}[e['pismo']]  # didot = Playfair Display (obalka)  # psane (Great Vibes), uzke velke (Anton)
    elif e.get('pismo')=='serif': k='DMSerifText-'+('Italic' if e.get('kurziva') else 'Regular')  # serif z Luxe packu (Shine, Write)
    else:
        r={'black':'Black','extrabold':'ExtraBold','bold':'Bold','semibold':'SemiBold','medium':'Medium','regular':'Regular','light':'Light'}[e.get('vaha','bold')]; rod={'inter':'Inter','quicksand':'Quicksand'}.get(e.get('pismo'),'Poppins')
        if rod=='Quicksand': r={'Black':'Bold','ExtraBold':'Bold'}.get(r,r)  # Quicksand ma jen Light-Bold, bez kurzivy
        k=f'{rod}-'+(r+('Italic' if e.get('kurziva') else '')).replace('RegularItalic','Italic')
        if k not in _tf:
            try: font_soubor(k)
            except SystemExit: k=f'{rod}-{r}'  # rez bez kurzivy
    if k not in _tf:
        d=open(font_soubor(k),'rb').read(); _tf[k]=(skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(d)),hb.Font(hb.Face(hb.Blob(d))))
    f=skia.Font(_tf[k][0],e['vel']); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); f.setHinting(skia.FontHinting.kNone); return f,_tf[k][1]
def sazba(e):
    """pismena [(blob, x, stred)], sirka; vystredeno podle skutecne kresby, ne podle dosazeni fontu"""
    f,h=font(e); b=hb.Buffer(); b.add_str(e['text']); b.guess_segment_properties(); hb.shape(h,b,{'kern':True,'liga':False}); u=e['vel']/h.face.upem; tr=e.get('proklad',-.042 if e.get('vaha')=='regular' else -.045 if e.get('barva','').startswith('sklo') else -.03 if e.get('pismo')=='serif' else -.068)*e['vel']; x=0; q=[]
    for i,p in zip(b.glyph_infos,b.glyph_positions): q.append((i.codepoint,x+p.x_offset*u,i.cluster)); x+=p.x_advance*u+(tr if e['text'][i.cluster]!=' ' else (-tr if tr<0 else tr)+e['vel']*.02)  # mezera mezi slovy se nestahuje (u prostrkaneho pisma se nerusi)
    bd=f.getBounds([g for g,_,_ in q]); ink=[(x+r.left(),x+r.right()) for (_,x,_),r in zip(q,bd) if r.width()>0]; l=min(a for a,_ in ink); r=max(b for _,b in ink); out=[]
    for (g,x,cl),rc in zip(q,bd):
        if rc.width()<=0: continue
        B=skia.TextBlobBuilder(); B.allocRunPosH(f,[g],[0.],0); out.append((B.make(),x-(l+r)/2,e['text'][:cl].count(' ')))
    return out,r-l
def icon(c,kind,s,p):
    p=skia.Paint(p); p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(s*.07); p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join); q=skia.Path()
    if kind=='spendlik':
        q.moveTo(0,s*.5); q.cubicTo(-s*.12,s*.25,-s*.36,s*.1,-s*.36,-s*.14); q.arcTo(skia.Rect(-s*.36,-s*.5,s*.36,s*.22),180,180,False); q.cubicTo(s*.36,s*.1,s*.12,s*.25,0,s*.5); q.addCircle(0,-s*.14,s*.12)
    elif kind=='pudorys':
        q.addRect(skia.Rect(-s*.45,-s*.42,s*.45,s*.42)); q.moveTo(0,-s*.42); q.lineTo(0,-s*.12); q.moveTo(0,s*.12); q.lineTo(0,s*.42); q.moveTo(0,s*.12); q.lineTo(s*.18,s*.12); q.moveTo(s*.36,s*.12); q.lineTo(s*.45,s*.12)
    elif kind=='graf':
        q.moveTo(-s*.45,s*.32); q.lineTo(-s*.14,s*.02); q.lineTo(s*.06,s*.18); q.lineTo(s*.45,-s*.32); q.moveTo(s*.16,-s*.32); q.lineTo(s*.45,-s*.32); q.lineTo(s*.45,-s*.03)
    c.drawPath(q,p)
def orbit(c,e,t,name,hd):
    """fotky krouzi kolem postavy; zadni polovina je za ni, predni pred ni"""
    if not e['od']<=t<e['do']: return
    n=len(e['_imgs']); R=e.get('polomer',390); w=e['vel']; h=w*e.get('pomer',.78); F=1500; cx,cy,G=hd(e,t); R*=G; w*=G; h*=G; q=[]
    for m,im in enumerate(e['_imgs']):
        a=out5((t-e['od']-m*.05)/.7); b=in4((t-(e['do']-.5)-(n-1-m)*.02)/.34); g=a*(1-b)
        if g<.02: continue
        th=2*math.pi*(m/n+e.get('otacky',.3)*(t-e['od']))-2.6*(1-a)+1.5*b; q.append((math.cos(th),th,g,im,R*(1+.25*(1-g))))
    for z,th,g,im,rr in sorted(q,key=lambda v:v[0]):
        if (z>=0)!=(name=='vpredu'): continue
        P=[]
        for u,v in((-1,-1),(1,-1),(1,1),(-1,1)):
            X=rr*math.sin(th)+u*w/2*g*math.cos(th); Z=rr*z-u*w/2*g*math.sin(th); sc=F/(F-Z); P.append(skia.Point(cx+X*sc,cy+(v*h/2*g+Z*.15)*sc))
        if abs(P[1].x()-P[0].x())<2: continue
        M=skia.Matrix(); box=[skia.Point(0,0),skia.Point(w,0),skia.Point(w,h),skia.Point(0,h)]
        if not M.setPolyToPoly(box,P): continue
        c.save(); c.concat(M); rr2=skia.RRect.MakeRectXY(skia.Rect(0,0,w,h),w*.09,w*.09)
        if z>=0: c.drawRRect(rr2.makeOffset(0,8),skia.Paint(Color=0x50000000,MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,12),AntiAlias=True))
        c.clipRRect(rr2,True); K=max(w/im.width(),h/im.height()); sw,sh=w/K,h/K
        c.drawImageRect(im,skia.Rect.MakeXYWH((im.width()-sw)/2,(im.height()-sh)/2,sw,sh),skia.Rect(0,0,w,h),skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kLinear),skia.Paint(AntiAlias=True))
        if z<0: c.drawColor(skia.ColorSetARGB(int(70*-z),0,0,0),skia.BlendMode.kSrcATop)
        c.restore()
def draw(c,e,t,pos):
    """jeden prvek v case t; smery: zleva zprava shora zdola zoom prolnuti"""
    if not e['od']<=t<e['do']: return
    LX=e.get('luxe') if e.get('typ')!='karta' else None  # motor podle Luxe packu (luxe.py); jinak puvodni rezimy
    if LX: A=luxe.anim(e,t); dx,dy,sc,op,sp,lb=A['dx'],A['dy'],A['sc'],A['op'],A['sp'],A['lb']; v=u=''; di=1; b=0
    else: dx,dy,sc,op,sp,lb,v,u,di,b=_stare(e,t)
    X,Y,G=pos(e,t); sc*=G*(1+.02*(t-e['od'])/max(.1,e['do']-e['od']))
    c.save(); c.translate(X+dx*G,Y+dy*G); c.rotate(e.get('rotace',0)+(A['rot'] if LX else 0)); c.scale(sc,sc)
    op*=e.get('kryti',1)
    _kresli(c,e,t,op,sp,lb,v,u,di,b,LX,A if LX else None)
    c.restore()
def _stare(e,t):
    v=e.get('dovnitr','znaky'); u=e.get('ven','prolnuti'); L=('luxe','tracking','flicker')  # Luxe ma 0,7 s, na kratka slova v reelu zkraceno
    di,do=e.get('in_s',.55 if v in L else .34),e.get('out_s',.32 if u in L else .2); a=(1-2**(-11*clamp((t-e['od'])/di))) if di>.4 else out5((t-e['od'])/di); b=in4((t-(e['do']-do))/do) if e.get('ven','prolnuti') not in('strih','blik') else 0
    dx=dy=0; sc=1; D=e.get('draha',300); op=1 if v in('znaky','strih','flicker','follower','psani') else clamp(a*1.25) if v in L else min(1,(t-e['od'])/.09+.1)
    sp=1; lb=0  # Luxe: rozestup pismen a rozmazani
    if v=='luxe': dy=(1-a)*76; lb=(1-a)*.15
    if v=='tracking': sp=1+.21*(1-a); lb=(1-a)*.15
    if u=='luxe': dy+=b*76; lb+=b*.15
    if u=='tracking': sp*=1-.5*b; lb+=b*.15
    if v=='zleva': dx=-(1-a)*D
    if v=='zprava': dx=(1-a)*D
    if v=='shora': dy=-(1-a)*D*.6
    if v=='zdola': dy=(1-a)*D*.6
    if v=='zoom': sc=1+(1-a)*.16
    if v=='pop': sc=.4+.6*a
    if v=='prolnuti': op=a
    if u=='zprava': dx+=b*620
    if u=='zleva': dx-=b*620
    if u=='prolnuti': dy-=b*26
    if b>0: op*=1-b
    return dx,dy,sc,op,sp,lb,v,u,di,b
def _kresli(c,e,t,op,sp,lb,v,u,di,b,LX,A):
    if e.get('typ')=='karta':
        s=e['vel']; r=skia.RRect.MakeRectXY(skia.Rect(-s/2,-s/2,s/2,s/2),s*.17,s*.17)
        c.drawRRect(r,skia.Paint(Color=skia.ColorSetARGB(int(80*op),0,0,0),MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,18),AntiAlias=True))
        if e.get('obrazek'):
            im=e['_img']; k=max(s/im.width(),s/im.height()); w,h=s/k,s/k; c.save(); c.clipRRect(r,True); c.drawImageRect(im,skia.Rect.MakeXYWH((im.width()-w)/2,(im.height()-h)/2,w,h),skia.Rect(-s/2,-s/2,s/2,s/2),skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kLinear),skia.Paint(Alphaf=op)); c.restore()
        else:
            c.drawRRect(r,skia.Paint(Color=skia.ColorSetARGB(int(112*op),14,18,24),AntiAlias=True))
            col=PAL[e.get('barva','bila')]; icon(c,e['ikona'],s*.52,skia.Paint(AntiAlias=True,Alphaf=op,Shader=skia.GradientShader.MakeLinear([(-s*.3,0),(s*.3,0)],col)))
        c.drawRRect(r,skia.Paint(Color=skia.ColorSetARGB(int(120*op),255,255,255),Style=skia.Paint.kStroke_Style,StrokeWidth=2.5,AntiAlias=True))
    else:
        gs,w=e['_b']
        if 'pocitat' in e:  # Luxe Count: cislo dobehne na cilovou hodnotu
            a0,a1=e['pocitat']; n=round(a0+(a1-a0)*out5((t-e['od'])/e.get('delka',.8))); tx=e['sablona'].format(f'{n:,}'.replace(',',' '))
            if tx not in e['_cnt']: e['_cnt'][tx]=sazba({**e,'text':tx})
            gs,w=e['_cnt'][tx]
        V=e['vel']; col=PAL[e.get('barva','bila')]; glass=e.get('barva','').startswith('sklo'); soft=e.get('vaha')=='regular'; q=[]
        for i,(tb,x,slovo) in enumerate(gs):
            z=0; al=op
            yy=0; bb=0; n=len(gs); xo=0
            if LX: ga,xo,yy,bb=luxe.glyf(e,t,i,n,A); al*=ga
            if v=='znaky': z=out5((t-e['od']-abs(i-(n-1)/2)*e.get('krok',.02))/.4); al*=clamp(z*1.5); z=1-z
            if v=='psani' and i>=math.ceil(clamp((t-e['od'])/di)*n-1e-6): al=0  # Luxe Write: zleva doprava po znacich
            if u=='psani' and b>0 and i>=n-math.floor(b*n): al=0
            if v=='follower':  # Luxe Follower: pismena v nahodnem poradi
                kk=out5((t-e['od']-sorted(range(n),key=lambda j:zlib.crc32(f"{e['text']}{j}".encode())).index(i)*e.get('krok',.035))/.4); al*=clamp(kk*1.3); yy=(1-kk)*60; bb=(1-kk)*.15
            if al>.004: q.append((tb,x*sp+xo,z*V*.42+yy,al,z*V*.07+(lb+bb)*V))
        def vrstva(al,blur=0,ox=0,oy=0,mode=None,color=0,sh=None):
            for tb,x,yy,a1,bl in q:
                p=skia.Paint(AntiAlias=True,Color=color or 0xFF000000); p.setAlphaf(min(1,a1*al)); r=math.hypot(blur,bl)
                if r>.4 and mode is None: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,r))
                if sh: p.setShader(sh)
                if mode is not None: p.setBlendMode(mode)
                c.drawTextBlob(tb,x+ox,yy+oy,p)
        box=skia.Rect(-w/2-V*.6,-V*1.4,w/2+V*.6,V*1.1); OUT=skia.BlendMode.kDstOut
        if e.get('podklad'):  # zaobleny barevny podklad pod textem (styl klienta: bile pismo na fialove)
            pd=V*e.get('podklad_okraj',.32); rr=skia.RRect.MakeRectXY(skia.Rect(-w/2*sp-pd,-V*.84,w/2*sp+pd,V*.3),V*.22,V*.22)
            c.drawRRect(rr.makeOffset(0,V*.06),skia.Paint(AntiAlias=True,Color=skia.ColorSetARGB(int(110*op),0,0,0),MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,V*.14)))
            c.drawRRect(rr,skia.Paint(AntiAlias=True,Color=_hex(e['podklad'],int(255*op*e.get('podklad_kryti',1)))))
        # plocha vypln bez lesku; prechod vodorovne s jednim horkym mistem, pomalu se hybe
        m=-w/2+(t*.22%2)*w; sh=skia.GradientShader.MakeLinear([(m,-V*.1),(m+w*1.0,V*.05)],col,None,skia.TileMode.kMirror) if len(set(col))>1 else skia.Shaders.Color(col[0])
        # stin jako v Luxe packu (ResolveFX Drop Shadow: sila .88, vzdalenost 0, mekky): tmavy zavoj kolem pisma, bez posunu
        c.saveLayer(box); st=e.get('stin',1); vrstva(min(1,(.62 if soft else .58)*st),V*(.2 if soft else .16)*max(.5,st**.5)); vrstva(min(1,.3*st),max(2,V*.04))
        if glass: vrstva(1,0,0,0,OUT)
        c.restore(); vrstva(1,sh=sh)
        if glass: d=max(1.2,V*.007); c.saveLayer(box,skia.Paint(Alphaf=.4)); vrstva(1,color=0xFFFFFFFF); vrstva(1,0,d*.4,d,OUT); c.restore()
        if e.get('zare'): c.saveLayer(box,skia.Paint(Alphaf=.42,BlendMode=skia.BlendMode.kScreen)); vrstva(1,V*.11,sh=sh); c.restore()  # Luxe glow
        LS=luxe.lesk(e,t) if LX else None  # prejizdejici lesk jako Luxe Shine
        k,ug,zs,zm=LS if LS else (-1 if LX else (t-e.get('lesk',e['od']+.22))/.75,-34,.1,.32)
        if not soft and 0<k<1:
            m=-w*.8+w*1.6*smooth(k); ca,sa=math.cos(math.radians(-ug)),math.sin(math.radians(-ug)); G=lambda r,a:skia.GradientShader.MakeLinear([(m-r*ca,-r*sa),(m+r*ca,r*sa)],[0x00FFFFFF,a,0x00FFFFFF],[0,.5,1])
            vrstva(1,sh=G(V*zm,0x40FFFFFF)); vrstva(1,sh=G(V*zs,0xE6FFFFFF))
def luxe_blik(e,f):
    """Luxe Flicker: nahodne problikne behem 0,7 s prichodu nebo odchodu; True = snimek zhasnout"""
    if e.get('luxe'): return luxe.blik(e,f,FPS)
    h=lambda:(zlib.crc32(f'{e.get("text")}{f}'.encode())%1000)/1000
    k=(f/FPS-e['od'])/e.get('in_s',.55)
    if e.get('dovnitr')=='flicker' and 0<=k<1 and not (k>.77 or h()<k*1.15): return True
    k=(e['do']-f/FPS)/e.get('out_s',.4)
    return e.get('ven')=='flicker' and 0<k<1 and not (k>.77 or h()<k*1.15)
# ---------- motion grafika: celoobrazove karty, b-roll, odznak, blesk (popis v STYL.md)
MG=('zed','ui_okno','telefon','cmaranice','sklo_text','vylom','oddaleni','pozadi','vertigo','obrys','checklist','graf_cara','obalka','plocha','odznak','blesk','samolepka','statkarta','sklo','jmenovka','neon','emoji','zavorky','foto','castice')
def _hex(h,a=255): h=h.lstrip('#'); return skia.ColorSetARGB(a,int(h[0:2],16),int(h[2:4],16),int(h[4:6],16))
def _pod(e,x,i,R):
    """text uvnitr karty nebo odznaku -> prvek pro draw()"""
    d=dict(vel=120,y=0,x=0,vaha='bold',barva='bila',stin=.35,lesk=-99,pismo=e.get('pismo',PISMO_GRAF or 'inter'),dovnitr='zdola',draha=120,in_s=.4,ven='strih',od=e['od']+.08+.1*i,do=e['do'],kryti=1)
    d.update(x)
    if d['barva'].startswith('#'): d['barva']='plna'+d['barva']
    d['_cnt']={}; d['_b']=sazba({**d,'text':d['sablona'].format(f"{d['pocitat'][1]:,}".replace(',',' '))} if 'pocitat' in d else d); return d
_zrno=[]
def mg_priprav(e,R):
    e['_t']=[_pod(e,x,i,R) for i,x in enumerate(e.get('texty',[]))]
    if e.get('symbol'): e['_sym']=_pod(e,{'dovnitr':'zoom','in_s':.6,'barva':'bila','stin':0,'kryti':.1,'vaha':'black',**e['symbol']},0,R)
    if e.get('video'):
        n=math.ceil((e['do']-max(e['od'],0))*FPS)+2; vf=f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},'
        e['_v']=[np.ascontiguousarray(np.dstack([f,np.full(f.shape[:2],255,np.uint8)])) for f in frames(R(e['video']),e.get('video_od',0),n,W,H,'rgb24',np.uint8,vf)]; e['_vc']={}
    if e['typ']=='foto': e['_img']=obr(R(e['obrazek']))
    if e['typ']=='zed': e['_imgs']={i:obr(R(x)) for i,x in enumerate(e['karty']) if isinstance(x,str) and x.lower().endswith(('.jpg','.jpeg','.png','.webp'))}
    if e['typ']=='ui_okno': e['_imgs']=[obr(R(x)) for x in e.get('obrazky',[])]
    if e['typ']=='pozadi':
        if e.get('obrazek'): im=cv2.imread(R(e['obrazek']))[...,::-1]; k=max(W/im.shape[1],H/im.shape[0]); im=cv2.resize(im,(math.ceil(im.shape[1]*k),math.ceil(im.shape[0]*k)),interpolation=cv2.INTER_AREA); y0,x0=(im.shape[0]-H)//2,(im.shape[1]-W)//2; e['_bg']=im[y0:y0+H,x0:x0+W].astype(np.float32)/255
        else: b=np.array([[int(h[i:i+2],16)/255 for i in(1,3,5)] for h in e.get('barvy',['#5B2EE0','#14093F'])],np.float32); y=np.linspace(0,1,H); g=np.stack([np.interp(y,np.linspace(0,1,len(b)),b[:,j]) for j in range(3)],1).astype(np.float32); e['_bg']=np.repeat(g[:,None,:],W,1)
    if e['typ']=='odznak': e['_t']=[_pod(e,{'text':e['text'],'vel':e.get('vel',170),'vaha':'black','dovnitr':'pop','in_s':.35,'od':e['od']+.05,'proklad':-.02,'stin':.2},0,R)]+([_pod(e,{'text':e['pod'],'vel':e.get('vel',170)*.3,'vaha':'bold','y':e.get('vel',170)*.42,'dovnitr':'zdola','draha':40,'in_s':.3,'od':e['od']+.18,'proklad':.18,'stin':.2},1,R)] if e.get('pod') else [])
    if not _zrno:
        g=np.random.default_rng(3)
        for _ in range(4): z=(g.normal(128,40,(H//2,W//2))).clip(0,255).astype(np.uint8); _zrno.append(skia.Image.fromarray(np.ascontiguousarray(np.dstack([z,z,z,np.full_like(z,255)]))))
def _prubeh(e,t):
    i=e.get('in_s',.35); o=e.get('out_s',.3)
    a=1. if e.get('vstup','strih')=='strih' or e['od']<0 else out5((t-e['od'])/i)
    b=0. if e.get('vystup','strih')=='strih' else in4((t-(e['do']-o))/o)
    return a,b
def plocha(c,e,t):
    """celoobrazova karta nebo b-roll s textem"""
    a,b=_prubeh(e,t); v=e.get('vstup','strih'); u=e.get('vystup','strih'); sc=1; dx=dy=0; op=1
    if v=='zoom': sc*=1.18-.18*a; op*=clamp(a*1.6)
    if v=='zdola': dy+=(1-a)*H
    if v=='zleva': dx-=(1-a)*W
    if v=='zprava': dx+=(1-a)*W
    if v=='prolnuti': op*=a
    if u=='zoom': sc*=1+.25*b; op*=1-b
    if u=='prolnuti': op*=1-b
    if u=='nahoru': dy-=b*H
    if op<=.003: return
    c.save(); c.saveLayerAlpha(None,int(255*op)); c.translate(W/2+dx,H/2+dy); c.scale(sc,sc); c.translate(-W/2,-H/2)
    B=skia.Rect(-80,-80,W+80,H+80); pz=e.get('pozadi')
    if pz: c.drawRect(B,skia.Paint(Shader=skia.GradientShader.MakeLinear([(0,0),(0,H)],[_hex(x) for x in pz])) if isinstance(pz,list) else skia.Paint(Color=_hex(pz)))
    if e.get('_v'):
        j=min(len(e['_v'])-1,max(0,int((t-max(e['od'],0))*FPS))); im=e['_vc'].get(j)
        if im is None: e['_vc'].clear(); im=e['_vc'][j]=skia.Image.fromarray(e['_v'][j])
        k0,k1=e.get('ken',(1.,1.1)); z=k0+(k1-k0)*clamp((t-e['od'])/max(.1,e['do']-e['od'])); c.save(); c.translate(W/2,H/2); c.scale(z,z); c.translate(-W/2,-H/2)
        p=skia.Paint(AntiAlias=True)
        if e.get('cb'): k=[.3,.59,.11]; p.setColorFilter(skia.ColorFilters.Matrix(k+[0,0]+k+[0,0]+k+[0,0]+[0,0,0,1,0]))
        if e.get('ztmavit'): c.drawImageRect(im,skia.Rect(0,0,W,H),skia.SamplingOptions(skia.FilterMode.kLinear),p); c.drawRect(B,skia.Paint(Color=skia.ColorSetARGB(int(255*e['ztmavit']),0,0,0)))
        else: c.drawImageRect(im,skia.Rect(0,0,W,H),skia.SamplingOptions(skia.FilterMode.kLinear),p)
        c.restore()
    fx=lambda d,tt:(W/2+d.get('x',0),H/2+d.get('y',0),1.)
    if e.get('_sym'): draw(c,e['_sym'],t,fx)
    for d in e['_t']: draw(c,d,t,fx)
    ef=e.get('efekty',{})
    if ef.get('vinetace'): c.drawRect(B,skia.Paint(Shader=skia.GradientShader.MakeRadial((W/2,H/2),H*.75,[0x00000000,skia.ColorSetARGB(int(255*ef['vinetace']),0,0,0)],[.35,1])))
    if ef.get('zrno'): c.drawImageRect(_zrno[int(t*FPS)%4],skia.Rect(0,0,W,H),skia.SamplingOptions(),skia.Paint(Alphaf=ef['zrno'],BlendMode=skia.BlendMode.kOverlay))
    c.restore(); c.restore()
def odznak(c,e,t,pos):
    """odznak na hrudi: velky text a maly popisek v ramecku (jako „5 % RULE“)"""
    X,Y,G=pos(e,t); a=clamp((t-e['od'])/.38); s=(1+2.2*(a-1)**3+1.2*(a-1)**2) if a<1 else 1; ven=in4((t-(e['do']-.22))/.22)
    if a<=0 or ven>=1: return
    d=e['_t']; w=max(x['_b'][1] for x in d)+e.get('vel',170)*.5; h=e.get('vel',170)*(1.25 if len(d)>1 else .95); r=skia.RRect.MakeRectXY(skia.Rect(-w/2,-h*.72,w/2,h*.28+(e.get('vel',170)*.25 if len(d)>1 else 0)),h*.12,h*.12)
    c.save(); c.translate(X,Y); c.scale(G*s,G*s); c.saveLayerAlpha(None,int(255*clamp(a*2)*(1-ven)))
    c.drawRRect(r.makeOffset(0,10),skia.Paint(Color=0x70000000,MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,22),AntiAlias=True))
    c.drawRRect(r,skia.Paint(Color=_hex(e.get('vypln','#0d1420'),int(255*e.get('kryti',.62))),AntiAlias=True))
    c.drawRRect(r,skia.Paint(Color=0xE6FFFFFF,Style=skia.Paint.kStroke_Style,StrokeWidth=4,AntiAlias=True))
    for x in d: draw(c,x,t,lambda q,tt:(q.get('x',0),q.get('y',0),1.))
    c.restore(); c.restore()
def mg_kresli(c,e,t,pos):
    if e['typ']=='plocha': plocha(c,e,t)
    elif e['typ']=='odznak': odznak(c,e,t,pos)
    elif e['typ'] in KAT: KAT[e['typ']](c,e,t,pos)
    elif e['typ']=='blesk': k=clamp((t-e['od'])/max(.04,e['do']-e['od'])); c.drawRect(skia.Rect(-80,-80,W+80,H+80),skia.Paint(Color=_hex(e.get('barva','#ffffff'),int(255*e.get('sila',1)*(1-k)**2))))
def aberace(plan,els,t):
    """rozklad RGB v px: pulz na zacatku a konci karet s efekty.aberace"""
    A=0
    for e in els:
        k=(e.get('efekty') or {}).get('aberace')
        if e.get('typ')=='plocha' and k:
            for x in(e['od'],e['do']): A=max(A,k*max(0,1-abs(t-x)/.14))
            if e['od']<=t<e['do']: A=max(A,k*.18)
    return int(round(A*16))
def rgb_rozklad(img,k):
    o=img.copy(); o[...,0]=np.roll(img[...,0],k,1); o[...,2]=np.roll(img[...,2],-k,1)
    if img.shape[2]==4: o[...,3]=np.maximum(img[...,3],np.maximum(np.roll(img[...,3],k,1),np.roll(img[...,3],-k,1)))
    return o
# ---------- katalog motion grafiky (nazvy v KATALOG.md); samolepka, sklo pod panelem, fokus a prechody resi main()
def _pop(a): a=clamp(a); return 1+2.70158*(a-1)**3+1.70158*(a-1)**2  # nastup s prekmitem
_ft={}; PISMO_GRAF=None  # pismo vsech grafik (karty, odznak, sklo, jmenovka) z planu 'pismo'; None = puvodni
def _fnt(pismo,vaha,vel):
    if PISMO_GRAF and pismo in('inter','poppins'): pismo=PISMO_GRAF
    if (pismo,vaha) not in _ft: _ft[(pismo,vaha)]=font({'pismo':pismo,'vaha':vaha,'vel':10})[0].getTypeface()
    f=skia.Font(_ft[(pismo,vaha)],vel); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); return f
def _sirka(s,vel,vaha='bold',pismo='inter',proklad=0): f=_fnt(pismo,vaha,vel); return sum(f.measureText(x) for x in s)+proklad*vel*(len(s)-1) if proklad else f.measureText(s)
def _txt(c,s,x,y,vel,vaha='bold',barva=0xFFFFFFFF,zar='l',pismo='inter',proklad=0):
    """kratky popisek; y = uckari, zar l/s/p = vlevo/stred/vpravo, proklad = rozestup pismen (nasobek velikosti)"""
    f=_fnt(pismo,vaha,vel); w=_sirka(s,vel,vaha,pismo,proklad); x-=w if zar=='p' else w/2 if zar=='s' else 0; p=skia.Paint(AntiAlias=True,Color=barva)
    if not proklad: c.drawString(s,x,y,f,p); return w
    for ch in s: c.drawString(ch,x,y,f,p); x+=f.measureText(ch)+proklad*vel
    return w
def _cislo(e,t):
    if 'pocitat' not in e: return e.get('cislo','')
    a0,a1=e['pocitat']; n=a0+(a1-a0)*out5((t-e['od']-.15)/e.get('delka',.9))
    return e.get('sablona','{}').format(f"{n:,.{e.get('desetiny',0)}f}".replace(',',' ').replace('.',','))
def _stin(c,r,y,s,a=0x88): c.drawRRect(r.makeOffset(0,y),skia.Paint(Color=skia.ColorSetARGB(a,0,0,0),MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,s),AntiAlias=True))
def statkarta(c,e,t,pos):
    """/karty-za-rameny: tmava sklenena karta s cislem (popisek, cislo s odpoctem, pod, zeleny stitek)"""
    X,Y,G=pos(e,t); a=clamp((t-e['od'])/.45); ven=in4((t-(e['do']-.25))/.25)
    if a<=0 or ven>=1: return
    V=e.get('vel',1.); w,h=270*V,(200+(38 if e.get('stitek') else 0))*V; fl=math.sin((t-e['od'])*2.3+e.get('faze',0))*7
    c.save(); c.translate(X,Y+fl); c.rotate(e.get('rotace',0)*(1+1.5*(1-out5(a)))); s=_pop(a)*G; c.scale(s,s)
    c.saveLayerAlpha(None,int(255*clamp(a*2.5)*(1-ven))); r=skia.RRect.MakeRectXY(skia.Rect(-w/2,-h/2,w/2,h/2),26*V,26*V); _stin(c,r,14*V,26*V)
    c.drawRRect(r,skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,-h/2),(0,h/2)],[0xEB2A2E36,0xF20E1014])))
    c.drawRRect(r,skia.Paint(Color=0x3DFFFFFF,Style=skia.Paint.kStroke_Style,StrokeWidth=2*V,AntiAlias=True))
    L=-w/2+24*V; y=-h/2+44*V
    c.drawCircle(L+5*V,y-7*V,5*V,skia.Paint(AntiAlias=True,Color=_hex(e.get('tecka','#ff5a4f'))))
    _txt(c,e.get('popis','').upper(),L+18*V,y,19*V,'semibold',0xB3FFFFFF,proklad=.1)
    _txt(c,_cislo(e,t),L-3*V,y+84*V,78*V,'extrabold')
    if e.get('pod'): _txt(c,e['pod'],L,y+122*V,28*V,'medium',0x99FFFFFF)
    if e.get('stitek'):
        tw=_sirka(e['stitek'],19*V,'semibold'); c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(L,y+142*V,L+tw+26*V,y+176*V),17*V,17*V),skia.Paint(AntiAlias=True,Color=0x3822C55E))
        _txt(c,e['stitek'],L+13*V,y+166*V,19*V,'semibold',0xFF4ADE80)
    c.restore(); c.restore()
def _sklo_r(e,t):
    """obdelnik sklenene plochy na obrazovce, kryti, meritko (main pod nim rozmaze zaber)"""
    a=out5((t-e['od'])/.5); ven=in4((t-(e['do']-.3))/.3); w,h=e.get('sirka',820),e.get('vyska',380); x,y=e.get('x',W/2),e.get('y',1270)+(1-a)*70; s=.9+.1*a
    return skia.Rect(x-w*s/2,y-h*s/2,x+w*s/2,y+h*s/2),clamp(a*1.6)*(1-ven),s
def sklo(c,e,t,pos):
    """/sklo-graf: mlecne sklo, popisek, velke cislo s odpoctem, rostouci sloupce s popisky"""
    R_,op,s=_sklo_r(e,t)
    if op<=.003: return
    rr=skia.RRect.MakeRectXY(R_,36*s,36*s); c.save(); c.saveLayerAlpha(None,int(255*op))
    c.drawRRect(rr,skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,R_.top()),(0,R_.bottom())],[0x3DFFFFFF,0x12FFFFFF])))
    c.drawRRect(rr,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=2.5,Shader=skia.GradientShader.MakeLinear([(R_.left(),R_.top()),(R_.right(),R_.bottom())],[0xB8FFFFFF,0x2EFFFFFF,0x8CFFFFFF])))
    c.translate(R_.left(),R_.top()); c.scale(s,s); w,h=R_.width()/s,R_.height()/s
    _txt(c,e.get('popis',''),42,64,30,'medium',0xD9FFFFFF); _txt(c,_cislo(e,t),w-40,100,92,'bold',zar='p')
    S_=e.get('sloupce',[]); bw=(w-80)/max(1,len(S_)); base=h-64; top=150
    for i,(lab,v) in enumerate(S_):
        k=out5((t-e['od']-.3-.08*i)/.6); bh=max(16,(base-top)*v*k); x0=40+i*bw+bw*.15; x1=40+(i+1)*bw-bw*.15; br=skia.RRect.MakeRectXY(skia.Rect(x0,base-bh,x1,base),13,13)
        c.drawRRect(br,skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,base-bh),(0,base)],[0xF2FFFFFF,0x80FFFFFF])))
        _txt(c,lab,(x0+x1)/2,base+40,24,'medium',0xB3FFFFFF,zar='s')
    c.restore(); c.restore()
def jmenovka(c,e,t,pos):
    """/jmenovka: oranzova sikma cedulka se jmenem a tmavy stitek s roli; styl='cista' = decentni karta vlevo nahore (nepleta se s titulky)"""
    if e.get('styl')=='cista': return _jmenovka_cista(c,e,t)
    X,Y,G=pos(e,t); a=clamp((t-e['od'])/.4); b=clamp((t-e['od']-.2)/.35); ven=in4((t-(e['do']-.2))/.2)
    if a<=0 or ven>=1: return
    w=_sirka(e['jmeno'],72,'black','poppins')+60; h=104
    c.save(); c.translate(X,Y); c.scale(G*e.get('vel',1.),G*e.get('vel',1.)); c.saveLayerAlpha(None,int(255*(1-ven)))
    c.save(); c.rotate(e.get('rotace',-5)-22*(1-out5(a))); s=_pop(a); c.scale(s,s); r=skia.RRect.MakeRectXY(skia.Rect(-w/2,-h/2,w/2,h/2),20,20); _stin(c,r,10,16,0x70)
    c.drawRRect(r,skia.Paint(AntiAlias=True,Color=_hex(e.get('barva','#e8643c')))); _txt(c,e['jmeno'],0,26,72,'black',zar='s',pismo='poppins'); c.restore()
    if e.get('role') and b>0:
        rw=_sirka(e['role'].upper(),24,'bold',proklad=.14); c.save(); c.translate(0,h/2+4+(1-out5(b))*34); c.rotate(e.get('rotace',-5)*.4)
        c.saveLayerAlpha(None,int(255*clamp(b*2))); r=skia.RRect.MakeRectXY(skia.Rect(-rw/2-20,-2,rw/2+20,40),10,10); c.drawRRect(r,skia.Paint(AntiAlias=True,Color=0xF2141414))
        _txt(c,e['role'].upper(),0,28,24,'bold',zar='s',proklad=.14); c.restore(); c.restore()
    c.restore(); c.restore()
def _jmenovka_cista(c,e,t):
    a=out5((t-e['od'])/.5); ven=in4((t-(e['do']-.3))/.3)
    if a<=0 or ven>=1: return
    A=_hex(e.get('barva','#E8E36A')); jm=e['jmeno']; ro=(e.get('role') or '').upper(); V=e.get('vel_jmeno',44)
    w=max(_sirka(jm,V,'bold'),_sirka(ro,20,'semibold',proklad=.16) if ro else 0)+64; h=V+(58 if ro else 40); x0,y0=e.get('sx',60),e.get('sy',230)
    c.save(); c.saveLayerAlpha(None,int(255*clamp(a*1.4)*(1-ven))); c.translate(-(1-a)*40,0)
    R_=skia.Rect(x0,y0,x0+w,y0+h); _stin(c,_rr(R_,18),8,18,0x55); c.drawRRect(_rr(R_,18),skia.Paint(AntiAlias=True,Color=_hex(e.get('pozadi','#140B2E'),int(255*e.get('kryti',.78)))))
    c.drawRRect(_rr(skia.Rect(x0+18,y0+16,x0+24,y0+h-16),3),skia.Paint(AntiAlias=True,Color=A))
    c.save(); c.clipRect(skia.Rect(x0,y0,x0+24+(w-24)*a,y0+h)); _txt(c,jm,x0+40,y0+14+V*.82,V,'bold',0xFFFFFFFF)
    if ro: _txt(c,ro,x0+41,y0+h-20,20,'semibold',_hex(e.get('barva_role','#B9A6F5')),proklad=.16)
    c.restore(); c.restore(); c.restore()
IKONY=('domek','klic','graf','procenta','kalendar','telefon','mince','dokument','cepice','kosik')
def _ikona(n):
    """carove ikony v ctverci -0,5..0,5"""
    q=skia.Path()
    def L(*p,z=False):
        q.moveTo(*p[0]); [q.lineTo(*x) for x in p[1:]]
        if z: q.close()
    O=lambda x,y,r:q.addCircle(x,y,r)
    if n=='domek': L((-.46,-.02),(0,-.42),(.46,-.02)); L((-.33,-.14),(-.33,.42),(.33,.42),(.33,-.14)); L((-.09,.42),(-.09,.16),(.09,.16),(.09,.42))
    elif n=='klic': O(-.26,0,.19); L((-.07,0),(.46,0)); L((.3,0),(.3,.15)); L((.42,0),(.42,.12))
    elif n=='graf': L((-.42,-.44),(-.42,.42),(.46,.42)); L((-.3,.24),(-.08,.02),(.1,.14),(.4,-.26)); L((.22,-.26),(.4,-.26),(.4,-.08))
    elif n=='procenta': O(-.24,-.24,.13); O(.24,.24,.13); L((.34,-.36),(-.34,.36))
    elif n=='kalendar': q.addRRect(skia.RRect.MakeRectXY(skia.Rect(-.42,-.32,.42,.42),.07,.07)); L((-.42,-.1),(.42,-.1)); L((-.2,-.46),(-.2,-.2)); L((.2,-.46),(.2,-.2)); L((-.2,.1),(-.06,.1)); L((.08,.1),(.22,.1)); L((-.2,.26),(-.06,.26))
    elif n=='telefon': q.addRRect(skia.RRect.MakeRectXY(skia.Rect(-.27,-.47,.27,.47),.09,.09)); L((-.08,.36),(.08,.36))
    elif n=='mince': O(0,0,.42); O(0,0,.3); L((0,-.18),(0,.18))
    elif n=='dokument': L((-.32,-.45),(.14,-.45),(.34,-.25),(.34,.45),(-.32,.45),z=True); L((.14,-.45),(.14,-.25),(.34,-.25)); L((-.17,-.04),(.19,-.04)); L((-.17,.12),(.19,.12)); L((-.17,.28),(.06,.28))
    elif n=='cepice': L((-.48,-.12),(0,-.34),(.48,-.12),(0,.1),z=True); L((-.28,-.02),(-.28,.22),(0,.32),(.28,.22),(.28,-.02)); L((.48,-.12),(.48,.2))
    elif n=='kosik': L((-.48,-.36),(-.33,-.36),(-.2,.16),(.36,.16),(.46,-.22),(-.27,-.22)); O(-.13,.33,.07); O(.3,.33,.07)
    else: raise SystemExit(f'neznama ikona {n}, jsou: {IKONY}')
    return q
def neon(c,e,t,pos):
    """/neon-ikona: svitici zluta carova ikona, nakresli se a problikne"""
    X,Y,G=pos(e,t); k=clamp((t-e['od'])/e.get('in_s',.6)); f=round(t*FPS); h=lambda s:(zlib.crc32(f'{s}{f}{e["ikona"]}'.encode())%1000)/1000
    on=.12 if k<1 and h('a')<.4*(1-k) else 1.
    if t>e['do']-.25 and h('b')<.55: return
    if '_q' not in e: e['_q']=_ikona(e['ikona'])
    V=e.get('vel',280)*G; col=_hex(e.get('barva','#ffd84a')); pe=skia.TrimPathEffect.Make(0,max(.002,out5(k*1.1))) if k<1 else None
    c.save(); c.translate(X,Y+math.sin((t-e['od'])*2)*6); c.scale(V,V)
    for sw,bl,al,cl in((.12,.14,.35,col),(.07,.035,.85,col),(.032,0,1,0xFFFFF7CC)):
        p=skia.Paint(AntiAlias=True,Color=cl); p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(sw); p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join); p.setAlphaf(al*on)
        if bl: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,bl))
        if pe: p.setPathEffect(pe)
        c.drawPath(e['_q'],p)
    c.restore()
_EMO=[]
def _emo():
    if not _EMO:
        f=next((x for x in('C:/Windows/Fonts/seguiemj.ttf','/System/Library/Fonts/Apple Color Emoji.ttc','/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf') if os.path.exists(x)),None)
        if not f: raise SystemExit('chybi barevne emoji pismo')
        _EMO.append(skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(open(f,'rb').read())))
    return _EMO[0]
def emoji(c,e,t,pos):
    """/3d-ikona: barevna ikona (emoji), naskoci, kyve se a vznasi"""
    X,Y,G=pos(e,t); a=clamp((t-e['od'])/.45); ven=in4((t-(e['do']-.2))/.2)
    if a<=0 or ven>=1: return
    V=e.get('vel',220); f=skia.Font(_emo(),V); w=f.measureText(e['znak']); s=_pop(a)*G*(1-.5*ven); q=t-e['od']
    c.save(); c.translate(X,Y+math.sin(q*2.6+e.get('faze',0))*10); c.rotate(e.get('rotace',0)+math.sin(q*1.7)*4-25*(1-out5(a))); c.scale(s,s)
    c.saveLayer(None,skia.Paint(ImageFilter=skia.ImageFilters.DropShadow(0,V*.07,V*.06,V*.06,0x80000000))); c.drawString(e['znak'],-w/2,V*.36,f,skia.Paint(AntiAlias=True)); c.restore(); c.restore()
def zavorky(c,e,t,pos):
    """/fokus: rohove zavorky kolem obliceje (rozmazani pozadi dela main)"""
    X,Y,G=pos(e,t); u=G*e['_u']; a=out5((t-e['od'])/.35); ven=in4((t-(e['do']-.2))/.2)
    if t<e['od'] or ven>=1: return
    s=(1.55-.55*a)*e.get('vel',1.); hx,hy=.82*u*s,.95*u*s; cy=Y+.92*u; L=.32*u*e.get('vel',1.)
    p=skia.Paint(AntiAlias=True,Color=0xFFFFFFFF); p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(7); p.setAlphaf(clamp(a*1.5)*(1-ven))
    for sx in(-1,1):
        for sy in(-1,1): q=skia.Path(); q.moveTo(X+sx*hx,cy+sy*(hy-L)); q.lineTo(X+sx*hx,cy+sy*hy); q.lineTo(X+sx*(hx-L),cy+sy*hy); c.drawPath(q,p)
def _fokus_vaha(e,t,K):
    """kolik rozmazat: 0 v elipse kolem obliceje, 1 venku"""
    x,y,u=K.hlava(t); op=clamp((t-e['od'])/.35)*(1-in4((t-(e['do']-.25))/.25)); yy,xx=np.mgrid[0:H:4,0:W:4].astype(np.float32)
    d=np.hypot((xx-x)/(1.45*u),(yy-(y+.85*u))/(1.9*u)); return cv2.resize(np.clip((d-.8)/.45,0,1)*op,(W,H))
def foto(c,e,t,pos):
    """/foto-v-ruce: plovouci fotka se zaoblenymi rohy a popiskem"""
    X,Y,G=pos(e,t); a=clamp((t-e['od'])/.5); ven=in4((t-(e['do']-.22))/.22)
    if a<=0 or ven>=1: return
    im=e['_img']; w=e.get('sirka',300); h=w*e.get('pomer',1.4); s=_pop(a)*G*(1-.3*ven); q=t-e['od']
    c.save(); c.translate(X,Y+math.sin(q*2.2)*10+(1-out5(a))*90); c.rotate(e.get('rotace',6)+math.sin(q*1.5)*2); c.scale(s,s); c.saveLayerAlpha(None,int(255*clamp(a*2)*(1-ven)))
    r=skia.RRect.MakeRectXY(skia.Rect(-w/2,-h/2,w/2,h/2),24,24); _stin(c,r,16,22); c.save(); c.clipRRect(r,True); k=max(w/im.width(),h/im.height()); sw,sh=w/k,h/k
    c.drawImageRect(im,skia.Rect.MakeXYWH((im.width()-sw)/2,(im.height()-sh)/2,sw,sh),skia.Rect(-w/2,-h/2,w/2,h/2),skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kLinear),skia.Paint(AntiAlias=True))
    if e.get('popis'): c.drawRect(skia.Rect(-w/2,h/2-150,w/2,h/2),skia.Paint(Shader=skia.GradientShader.MakeLinear([(0,h/2-150),(0,h/2)],[0x00000000,0xB0000000]))); _txt(c,e['popis'],-w/2+22,h/2-26,46,'extrabold')
    c.restore(); c.drawRRect(r,skia.Paint(AntiAlias=True,Color=0x80FFFFFF,Style=skia.Paint.kStroke_Style,StrokeWidth=3)); c.restore(); c.restore()
def castice(c,e,t,pos):
    """/penize: vybuch emoji (bankovky), ktere odletuji a padaji"""
    n=e.get('pocet',16); P=np.random.default_rng(e.get('seed',7)).uniform(size=(n,6)); T=t-e['od']; x0,y0=e.get('x',W/2),e.get('y',H*.62)
    for i in range(n):
        tt=T-P[i,0]*.15
        if tt<=0: continue
        ang=-2.35+1.55*P[i,1]; v=1300+1100*P[i,2]; x=x0+math.cos(ang)*v*tt; y=y0+math.sin(ang)*v*tt+1600*tt*tt
        if y>H+250: continue
        V=90+70*P[i,3]; f=skia.Font(_emo(),V); w=f.measureText(e['znak'])
        c.save(); c.translate(x,y); c.rotate((P[i,4]-.5)*900*tt); c.scale(min(1,tt/.08)*(.25+.75*abs(math.cos(tt*7+P[i,5]*6))),min(1,tt/.08)); c.drawString(e['znak'],-w/2,V*.36,f,skia.Paint(AntiAlias=True)); c.restore()
# ---------- efekty podle inspirace „17 video effects“ (inspirace/efekty_17): checklist, graf-cara, obalka
def _fajfka(c,x,y,s,col):
    p=skia.Path(); p.moveTo(x-.42*s,y+.02*s); p.lineTo(x-.12*s,y+.3*s); p.lineTo(x+.44*s,y-.3*s)
    c.drawPath(p,skia.Paint(AntiAlias=True,Color=col,Style=skia.Paint.kStroke_Style,StrokeWidth=.2*s,StrokeCap=skia.Paint.kRound_Cap,StrokeJoin=skia.Paint.kRound_Join))
def _check_r(e,t):
    """obdelnik checklistu na obrazovce, kryti, meritko (main pod nim rozmaze zaber jako matne sklo)"""
    a=out5((t-e['od'])/.45); ven=in4((t-(e['do']-.3))/.3); n=len(e['polozky']); M=e.get('vel',.85); w=e.get('sirka',860); h=118+n*94+28; s=(.92+.08*a)*M
    x,y=W/2,e.get('y',110)+h*M/2+(1-a)*40
    return skia.Rect(x-w*s/2,y-h*s/2,x+w*s/2,y+h*s/2),clamp(a*1.8)*(1-ven),s
def checklist(c,e,t,pos):
    """/checklist: tmave matne sklo, nadpis verzalkami, pocitadlo „1 z 3“, zluty pruh postupu; polozky se vypisou a odskrtnou"""
    R_,op,s=_check_r(e,t)
    if op<=.003: return
    A=_hex(e.get('barva','#E8E36A')); P=e['polozky']; n=len(P)
    zobraz=[p[1] for p in P]; odskrt=[p[2] if len(p)>2 else (P[i+1][1]-.12 if i+1<n else e['do']-.55) for i,p in enumerate(P)]
    hotovo=sum(1 for x in odskrt if t>=x)
    rr=skia.RRect.MakeRectXY(R_,34*s,34*s); c.save(); c.saveLayerAlpha(None,int(255*op)); _stin(c,rr,18,34,0x66)
    c.drawRRect(rr,skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,R_.top()),(0,R_.bottom())],[0xC72A2A2C,0xD9161618])))
    c.drawRRect(rr,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=2,Color=0x2EFFFFFF))
    c.translate(R_.left(),R_.top()); c.scale(s,s); w=R_.width()/s; L=44
    c.drawCircle(L+4,58,5,skia.Paint(AntiAlias=True,Color=A)); _txt(c,e.get('nadpis','').upper(),L+20,66,23,'semibold',0x99FFFFFF,proklad=.14)
    k=f"{hotovo} z {n}" if e.get('cesky',True) else f"{hotovo} of {n}"; kw=_sirka(k,24,'bold')
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(w-L-kw-28,38,w-L,80),21,21),skia.Paint(AntiAlias=True,Color=0x26FFFFFF)); _txt(c,k,w-L-14,67,24,'bold',0xF2FFFFFF,zar='p')
    pr=sum(out5((t-x)/.4) for x in odskrt)/n; c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(L,96,w-L,103),3.5,3.5),skia.Paint(AntiAlias=True,Color=0x1FFFFFFF))
    if pr>0: c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(L,96,L+(w-2*L)*pr,103),3.5,3.5),skia.Paint(AntiAlias=True,Color=A))
    for i,(txt,*_) in enumerate(P):
        y=128+i*94+47; vid=t>=zobraz[i]; hot=t>=odskrt[i]; akt=vid and not hot
        if akt:
            q=out5((t-zobraz[i])/.3); c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(L-14,y-40,w-L+14,y+40),18,18),skia.Paint(AntiAlias=True,Color=skia.ColorSetARGB(int(22*q),255,255,255)))
        cx=L+20
        if hot:
            q=_pop(clamp((t-odskrt[i])/.32)); c.drawCircle(cx,y,19*q,skia.Paint(AntiAlias=True,Color=A)); _fajfka(c,cx,y,22*q,0xFF1A1A1A)
        else: c.drawCircle(cx,y,18,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=3,Color=0xA6FFFFFF if vid else 0x4DFFFFFF))
        if not vid:  # zatim neodkryta polozka = sedy pruh
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(cx+42,y-6,cx+42+(w-2*L)*(.42 if i%2 else .55),y+6),6,6),skia.Paint(AntiAlias=True,Color=0x24FFFFFF)); continue
        q=out5((t-zobraz[i])/.38); tw=_sirka(txt,42,'semibold'); c.save(); c.clipRect(skia.Rect(cx+40,y-50,cx+44+tw*q+30,y+50))
        _txt(c,txt,cx+44,y+15,42,'semibold',(A&0x00FFFFFF)|0xFF000000 if hot else 0xFFFFFFFF); c.restore()
    c.restore(); c.restore()
def _sipka(c,x,y,s,col):
    p=skia.Path(); p.moveTo(x-.35*s,y+.35*s); p.lineTo(x+.35*s,y-.35*s); p.moveTo(x-.12*s,y-.35*s); p.lineTo(x+.35*s,y-.35*s); p.lineTo(x+.35*s,y+.12*s)
    c.drawPath(p,skia.Paint(AntiAlias=True,Color=col,Style=skia.Paint.kStroke_Style,StrokeWidth=.16*s,StrokeCap=skia.Paint.kRound_Cap,StrokeJoin=skia.Paint.kRound_Join))
def graf_cara(c,e,t,pos):
    """/graf-cara: mrizka a svitici cara grafu za hlavou, roste zleva doprava, bily -> barevny prechod, stitek s carkovanou carou a pulzujici bod"""
    a=clamp((t-e['od'])/.35); ven=in4((t-(e['do']-.3))/.3)
    if a<=0 or ven>=1: return
    A=_hex(e.get('barva','#F2EE6E')); hd=e.get('popisky',['Po','Út','St','Čt','Pá','So','Ne']); v=e.get('hodnoty',[.1,.12,.15,.2,.45,.75,1.]); n=len(v)
    x0,x1=e.get('x0',90),W-e.get('x0',90); yt=e.get('y',330); y0,y1=yt+70,yt+e.get('vyska',470); X=lambda i:x0+(x1-x0)*i/(n-1); Y=lambda q:y1-(y1-y0)*q
    c.save(); c.saveLayerAlpha(None,int(255*a*(1-ven)))
    zt=e.get('ztmavit',.5)
    if zt: c.drawRect(skia.Rect(-80,-80,W+80,y1+260),skia.Paint(Shader=skia.GradientShader.MakeLinear([(0,0),(0,y1+260)],[skia.ColorSetARGB(int(255*zt),8,8,10),skia.ColorSetARGB(int(255*zt*.85),8,8,10),0x00000000],[0,.7,1])))
    g=skia.Paint(AntiAlias=True,Color=0x33FFFFFF,StrokeWidth=1.5)
    for i in range(n): c.drawLine(X(i),y0-20,X(i),y1+40,g); _txt(c,hd[i] if i<len(hd) else '',X(i),yt+20,28,'semibold',0xD9FFFFFF,zar='s')
    for j in range(4): yy=y0+(y1-y0)*j/3; c.drawLine(x0-30,yy,x1+30,yy,g)
    k=out5((t-e['od']-.15)/e.get('delka',1.6)); q=skia.Path(); q.moveTo(X(0),Y(v[0]))
    for i in range(1,n): q.lineTo(X(i),Y(v[i]))
    me=skia.PathMeasure(q,False); L=me.getLength(); pe=skia.TrimPathEffect.Make(0,max(.001,k)); sh=skia.GradientShader.MakeLinear([(x0,0),(x1,0)],[0xFFFFFFFF,0xFFFFFFFF,A,A],[0,.45,.65,1])
    for sw,bl,al in((26,16,.35),(12,5,.6),(5,0,1)):
        p=skia.Paint(AntiAlias=True,Shader=sh,Style=skia.Paint.kStroke_Style,StrokeWidth=sw,StrokeCap=skia.Paint.kRound_Cap,StrokeJoin=skia.Paint.kRound_Join,PathEffect=pe); p.setAlphaf(al)
        if bl: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,bl))
        c.drawPath(q,p)
    xk=x0+(x1-x0)*k*1.0; ok,pt,_=(lambda r:(True,r[0],r[1]))(me.getPosTan(L*k)) if k>0 else (False,None,None)
    for i in range(n):  # body, kam uz cara dorazila
        if X(i)<=pt.x()+1 if ok else False:
            col=A if X(i)>x0+(x1-x0)*.55 else 0xFFFFFFFF; c.drawCircle(X(i),Y(v[i]),9,skia.Paint(AntiAlias=True,Color=0xFF111111)); c.drawCircle(X(i),Y(v[i]),6,skia.Paint(AntiAlias=True,Color=col))
    st=e.get('stitek'); si=e.get('stitek_bod',n-3)
    if st and ok and pt.x()>=X(si)-1:
        b=clamp((t-e['od']-.15-e.get('delka',1.6)*si/(n-1)*.6)/.35); xs,ys=X(si),Y(v[si])
        for r_ in range(2):  # pulzujici kruh
            ph=((t*1.3+r_*.5)%1); c.drawCircle(xs,ys,10+34*ph,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=3,Color=(A&0x00FFFFFF)|(int(200*(1-ph))<<24)))
        d=skia.Paint(AntiAlias=True,Color=0xCCFFFFFF,StrokeWidth=2.5,PathEffect=skia.DashPathEffect.Make([10,9],0)); c.drawLine(xs,yt+60,xs,ys-12,d)
        tw=_sirka(st,34,'bold'); pw=tw+(78 if e.get('sipka',True) else 44); s=_pop(b); c.save(); c.translate(xs,yt+70); c.scale(s,s)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(-pw/2,-30,pw/2,30),30,30),skia.Paint(AntiAlias=True,Color=A)); _txt(c,st,-pw/2+22,12,34,'bold',0xFF141414)
        if e.get('sipka',True): _sipka(c,pw/2-30,0,22,0xFF141414)
        c.restore()
    if ok and k<1: c.drawCircle(pt.x(),pt.y(),14,skia.Paint(AntiAlias=True,Color=A,MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,10)))
    c.restore(); c.restore()
def obalka(c,e,t,pos):
    """/obalka (Cover Story): obri patkovy nadpis jako na obalce casopisu za hlavou (pismena vyjedou zespodu), tenky ramecek"""
    a=clamp((t-e['od'])/.9); ven=in4((t-(e['do']-.3))/.3)
    if a<=0 or ven>=1: return
    X,Yh,G=pos(e,t); txt=e['text']; pr=e.get('proklad',.14); f=_fnt('didot','regular',100); w100=sum(f.measureText(ch) for ch in txt)+pr*100*(len(txt)-1)
    V=e.get('vel') or (W*e.get('sirka',.86))/w100*100; f=_fnt('didot','regular',V); base=e.get('y',Yh+V*.42) if 'y' in e else Yh+V*.42
    c.save(); c.saveLayerAlpha(None,int(255*(1-ven)))
    rk=out5((t-e['od'])/.7); m=36
    if e.get('ramecek',True):
        p=skia.Path(); p.addRect(skia.Rect(m,m,W-m,H-m)); c.drawPath(p,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=2,Color=0xB3FFFFFF,PathEffect=skia.TrimPathEffect.Make(0,max(.001,rk))))
    x=W/2-(sum(f.measureText(ch) for ch in txt)+pr*V*(len(txt)-1))/2
    for i,ch in enumerate(txt):
        q=out5((t-e['od']-.06*i)/.55); cw=f.measureText(ch)
        if q>0:
            c.save(); c.clipRect(skia.Rect(x-30,base-V*(.9*q)-V*.1,x+cw+30,base+V*.3))
            if e.get('stin',.45): c.drawString(ch,x,base+(1-q)*V*.35+6,f,skia.Paint(AntiAlias=True,Color=skia.ColorSetARGB(int(255*e.get('stin',.45)),0,0,0),MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,V*.05)))
            c.drawString(ch,x,base+(1-q)*V*.35,f,skia.Paint(AntiAlias=True,Color=_hex(e.get('barva','#ffffff')))); c.restore()
        x+=cw+pr*V
    c.restore(); c.restore()
# ---------- dalsi efekty z inspirace (efekty_17): zed, ui_okno, telefon, cmaranice+obrys, sklo_text, vylom, oddaleni, pozadi, vertigo
def _rr(R_,r): return skia.RRect.MakeRectXY(R_,r,r)
def _vstup(e,t,i=.45,o=.3): return out5((t-e['od'])/i),in4((t-(e['do']-o))/o)
def _argb(a,c): return (int(255*clamp(a))<<24)|(c&0xFFFFFF)
def _zalom(s,vel,vaha,pismo,sirka):
    r=[]; a=''
    for w in s.split():
        b=(a+' '+w).strip()
        if a and _sirka(b,vel,vaha,pismo)>sirka: r.append(a); a=w
        else: a=b
    return r+[a] if a else r
def _obr_cover(c,im,R_,r=0):
    """obrazek vyplni obdelnik (orizne prebytek)"""
    k=max(R_.width()/im.width(),R_.height()/im.height()); sw,sh=R_.width()/k,R_.height()/k; sx,sy=(im.width()-sw)/2,(im.height()-sh)/2
    c.save(); c.clipRRect(_rr(R_,r),doAntiAlias=True); c.drawImageRect(im,skia.Rect(sx,sy,sx+sw,sy+sh),R_,skia.SamplingOptions(skia.FilterMode.kLinear),skia.Paint(AntiAlias=True)); c.restore()
def zed(c,e,t,pos):
    """/zed (Headline Wall, Couch Wall): za postavou se jedna po druhe prisprendli karty: papirove titulky, tmave prispevky se statistikou nebo fotky"""
    a,ven=_vstup(e,t,.3,.3)
    if a<=0 or ven>=1: return
    Kt=e['karty']; n=len(Kt); g=np.random.default_rng(e.get('seed',5)); P=g.random((n,3)); por=g.permutation(n)
    c.save(); c.saveLayerAlpha(None,int(255*(1-ven)))
    zt=e.get('ztmavit',.35)
    if zt: c.drawRect(skia.Rect(-80,-80,W+80,H+80),skia.Paint(Color=skia.ColorSetARGB(int(255*zt*a),0,0,0)))
    sl=e.get('sloupce',3); rad=math.ceil(n/sl); y0,y1=e.get('y0',110),e.get('y1',1050); cw=(W-40)/sl; st=e.get('styl','papir'); V=e.get('vel',34)
    pis,vh=('didot','regular') if st=='papir' else ('poppins','bold')
    for i,k in enumerate(Kt):
        q=clamp((t-e['od']-.05-e.get('rozestup',.12)*por[i])/.32)
        if q<=0: continue
        cx=20+cw*(i%sl+.5)+(P[i,0]-.5)*70; cy=y0+(y1-y0)*(i//sl+.5)/rad+(P[i,1]-.5)*60; ww=cw*.84
        c.save(); c.translate(cx,cy+(1-out5(q))*30); c.rotate((P[i,2]-.5)*12); s=_pop(q); c.scale(s,s); c.saveLayerAlpha(None,int(255*clamp(q*3)))
        if i in e.get('_imgs',{}):
            im=e['_imgs'][i]; hh=ww*im.height()/im.width(); R_=skia.Rect(-ww/2,-hh/2,ww/2,hh/2); fr=R_.makeOutset(10,10)
            _stin(c,_rr(fr,6),10,16,0x70); c.drawRRect(_rr(fr,6),skia.Paint(AntiAlias=True,Color=0xFFFFFFFF)); _obr_cover(c,im,R_,2)
        else:
            txt,stat=(k[0],k[1]) if isinstance(k,list) else (k,None); post=st=='post'
            ln=_zalom(txt,V,vh,pis,ww-44); lh=V*1.2; hd=50 if post else 0; hh=len(ln)*lh+40+hd+(46 if stat else 0); R_=skia.Rect(-ww/2,-hh/2,ww/2,hh/2)
            if post:
                _stin(c,_rr(R_,22),12,20,0x90); c.drawRRect(_rr(R_,22),skia.Paint(AntiAlias=True,Color=0xF51C1C20)); c.drawRRect(_rr(R_,22),skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=2,Color=0x26FFFFFF))
                c.drawCircle(-ww/2+38,-hh/2+38,15,skia.Paint(AntiAlias=True,Color=_hex(e.get('barva','#E8E36A')))); c.drawRRect(_rr(skia.Rect(-ww/2+64,-hh/2+32,-ww/2+64+ww*.35,-hh/2+44),6),skia.Paint(AntiAlias=True,Color=0x40FFFFFF)); col=0xFFFFFFFF
            else:
                _stin(c,_rr(R_,4),10,14,0x80); c.drawRRect(_rr(R_,4),skia.Paint(AntiAlias=True,Color=0xFFF4F0E6)); col=0xFF161616
                c.save(); c.rotate(-4); c.drawRect(skia.Rect(-46,-hh/2-16,46,-hh/2+18),skia.Paint(AntiAlias=True,Color=0xB0E6DCC2)); c.restore()
            y=-hh/2+22+hd+V*.95
            for l in ln: _txt(c,l,-ww/2+22,y,V,vh,col,pismo=pis); y+=lh
            if stat:
                y+=6; p=skia.Path(); p.moveTo(-ww/2+24,y-18); p.lineTo(-ww/2+24,y+2); p.lineTo(-ww/2+40,y-8); p.close(); c.drawPath(p,skia.Paint(AntiAlias=True,Color=0xB3FFFFFF if post else 0xB3161616))
                _txt(c,stat,-ww/2+50,y,26,'semibold',0xB3FFFFFF if post else 0xB3161616)
        c.restore(); c.restore()
    c.restore(); c.restore()
def ui_okno(c,e,t,pos):
    """/ui-okno (UI World): svetle okno aplikace v horni casti za postavou: nazev, rada nahledu, zvyraznovac se stitkem, pole, do ktereho se pise"""
    a,ven=_vstup(e,t,.5,.3)
    if a<=0 or ven>=1: return
    A=_hex(e.get('barva','#E8E36A')); m=e.get('pocet',5); x0,x1=40,W-40; y0=e.get('y',90)-(1-a)*70
    kx0,kx1=x0+44,x1-44; tw=(kx1-kx0-60-(m-1)*16)/m; th=tw*1.3; ky=y0+140; fy=ky+30+th+36; kb=fy+96+30; R_=skia.Rect(x0,y0,x1,kb+44)
    c.save(); c.saveLayerAlpha(None,int(255*clamp(a*1.5)*(1-ven)))
    _stin(c,_rr(R_,46),22,40,0x60); c.drawRRect(_rr(R_,46),skia.Paint(AntiAlias=True,Color=_hex(e.get('pozadi','#F6F3EE'))))
    nd=e.get('nadpis','')
    if nd: w=_sirka(nd,40,'semibold'); _txt(c,nd,W/2+18,y0+90,40,'semibold',0xFF2A2A2A,zar='s'); _hvezdicka(c,W/2-w/2-22,y0+76,15,_hex(e.get('ikona_barva','#D97757')))
    K_=skia.Rect(kx0,ky,kx1,kb); c.drawRRect(_rr(K_,30),skia.Paint(AntiAlias=True,Color=0xFFFFFFFF)); c.drawRRect(_rr(K_,30),skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=2,Color=0x1A000000))
    ims=e.get('_imgs',[])
    for i in range(m):
        q=_pop((t-e['od']-.25-.1*i)/.3)
        if q<=0: continue
        xx=kx0+30+i*(tw+16)+tw/2; yy=ky+30+th/2; R2=skia.Rect(xx-tw/2*q,yy-th/2*q,xx+tw/2*q,yy+th/2*q)
        if i<len(ims): _obr_cover(c,ims[i],R2,14)
        else: c.drawRRect(_rr(R2,14),skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,R2.top()),(0,R2.bottom())],[0xFFE4DED4,0xFFCFC7BA])))
    st=e.get('stitek')
    if st:
        q=out5((t-e['stitek_od'])/.35)
        if q>0:
            sw=_sirka(st,30,'bold')+40; c.save(); c.translate(kx1-30-sw/2,ky+30+th*.3); c.rotate(-4)
            c.drawRect(skia.Rect(-sw/2,-26,-sw/2+sw*q,26),skia.Paint(AntiAlias=True,Color=A)); c.save(); c.clipRect(skia.Rect(-sw/2,-40,-sw/2+sw*q,40)); _txt(c,st,0,11,30,'bold',0xFF141414,zar='s'); c.restore(); c.restore()
    F=skia.Rect(kx0+30,fy,kx1-30,fy+80); s=e.get('psani',''); ps=e['psani_od']; n=int(len(s)*clamp((t-ps)/max(.4,len(s)*.055)))
    if n: _txt(c,s[:n],F.left()+4,F.top()+48,34,'medium',0xFF222222)
    else: _txt(c,e.get('napoveda','Napiš zprávu…'),F.left()+4,F.top()+48,34,'medium',0x66000000)
    if (t*2)%1<.55: cx=F.left()+8+(_sirka(s[:n],34,'medium') if n else 0); c.drawRect(skia.Rect(cx,F.top()+16,cx+3,F.top()+58),skia.Paint(Color=0xFF333333))
    c.drawCircle(kx1-62,fy+40,30,skia.Paint(AntiAlias=True,Color=A if n==len(s) and s else 0x22000000)); _sipka(c,kx1-62,fy+40,22,0xFF141414)
    c.restore(); c.restore()
def _hvezdicka(c,x,y,r,col):
    for i in range(6):
        a=i*math.pi/6; c.drawLine(x-math.cos(a)*r,y-math.sin(a)*r,x+math.cos(a)*r,y+math.sin(a)*r,skia.Paint(AntiAlias=True,Color=col,StrokeWidth=r*.32,StrokeCap=skia.Paint.kRound_Cap))
def telefon(c,e,t,pos):
    """/telefon (Phone Mockup): telefon vedle hlavy, v nem chat se zpravami, ktere naskakuji v case"""
    X,Y,G=pos(e,t); a,ven=_vstup(e,t,.55,.3)
    if a<=0 or ven>=1: return
    A=_hex(e.get('barva','#E8E36A')); w=e.get('sirka',330); h=w*2.05; B=skia.Rect(-w/2,-h/2,w/2,h/2); S=B.makeInset(12,12)
    c.save(); c.translate(X+(1-a)*420,Y+math.sin(t*1.6)*6); c.rotate(e.get('rotace',4)+(1-a)*14); c.scale(G,G); c.saveLayerAlpha(None,int(255*clamp(a*1.6)*(1-ven)))
    _stin(c,_rr(B,w*.16),26,42,0x99); c.drawRRect(_rr(B,w*.16),skia.Paint(AntiAlias=True,Color=0xFF1A1A1E)); c.drawRRect(_rr(B,w*.16),skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=4,Color=0xFF55555E))
    c.drawRRect(_rr(S,w*.13),skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,S.top()),(0,S.bottom())],[0xFF101014,0xFF18181E])))
    c.drawRRect(_rr(skia.Rect(-w*.15,S.top()+14,w*.15,S.top()+40),13),skia.Paint(AntiAlias=True,Color=0xFF000000))
    c.drawCircle(S.left()+34,S.top()+84,14,skia.Paint(AntiAlias=True,Color=A)); _txt(c,e.get('aplikace','Asistent'),S.left()+58,S.top()+92,22,'semibold',0xF2FFFFFF)
    c.drawLine(S.left()+16,S.top()+116,S.right()-16,S.top()+116,skia.Paint(Color=0x1FFFFFFF,StrokeWidth=1.5))
    c.save(); c.clipRect(skia.Rect(S.left(),S.top()+118,S.right(),S.bottom()-(84 if e.get('tlacitko') else 20))); bub=[]
    for z in e['zpravy']:
        if t<z[1]: continue
        ja=len(z)>2 and z[2]=='ja'; ln=_zalom(z[0],21,'semibold','poppins',w*.6); bw=max(_sirka(l,21,'semibold') for l in ln)+30; bh=len(ln)*27+20; bub.append((ln,bw,bh,ja,out5((t-z[1])/.3)))
    tot=sum(b[2]+12 for b in bub); dost=S.height()-118-(104 if e.get('tlacitko') else 40); y=S.top()+134-max(0,tot-dost)
    for ln,bw,bh,ja,q in bub:
        x=S.right()-16-bw if ja else S.left()+16; yy=y+(1-q)*24; R2=skia.Rect(x,yy,x+bw,yy+bh)
        c.drawRRect(_rr(R2,18),skia.Paint(AntiAlias=True,Color=_argb(q,A if ja else 0xFF2E2E36)))
        for j,l in enumerate(ln): _txt(c,l,x+15,yy+34+j*27,21,'semibold',_argb(q,0xFF141414 if ja else 0xFFFFFFFF))
        y+=bh+12
    c.restore()
    if e.get('tlacitko'):
        q=out5((t-e['tlacitko_od'])/.3)
        if q>0: R2=skia.Rect(S.left()+40,S.bottom()-74,S.right()-40,S.bottom()-24); c.drawRRect(_rr(R2,25),skia.Paint(AntiAlias=True,Color=_argb(q,A))); _txt(c,e['tlacitko'],0,R2.bottom()-16,22,'bold',_argb(q,0xFF141414),zar='s')
    c.restore(); c.restore()
def _tvar(n):
    """rucne kreslene ikony: seznam (body, uzavreno) v jednotkach -1..1"""
    L=np.linspace; pi=math.pi
    if n=='srdce': return [([(16*math.sin(a)**3/17,-(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))/17+.1) for a in L(0,2*pi,44)[:-1]],True)]
    if n=='hvezda': return [([(math.sin(i*pi/5)*(1 if i%2==0 else .45),-math.cos(i*pi/5)*(1 if i%2==0 else .45)+.08) for i in range(10)],True)]
    if n=='sipka': return [([((1-u)**2*-.9+2*(1-u)*u*-.6+u*u*.8,(1-u)**2*.7+2*(1-u)*u*-.6+u*u*-.5) for u in L(0,1,16)],False),([(.38,-.72),(.8,-.5),(.6,-.08)],False)]
    if n=='blesk': return [([(-.15,-1),(.55,-1),(.12,-.15),(.6,-.15),(-.35,1),(-.02,.1),(-.48,.1)],True)]
    if n=='smajlik': return [([(math.cos(a),math.sin(a)) for a in L(0,2*pi,40)[:-1]],True),([(-.35,-.38),(-.35,-.12)],False),([(.35,-.38),(.35,-.12)],False),([(.55*math.cos(a),.05+.55*math.sin(a)) for a in L(.35,pi-.35,14)],False)]
    if n=='otaznik': return [([(.42*math.cos(a),-.45+.42*math.sin(a)) for a in L(pi*1.05,pi*2.5,18)]+[(0,.35)],False),([(.08*math.cos(a),.78+.08*math.sin(a)) for a in L(0,2*pi,10)[:-1]],True)]
    if n=='vykricnik': return [([(0,-1),(0,.38)],False),([(.09*math.cos(a),.8+.09*math.sin(a)) for a in L(0,2*pi,10)[:-1]],True)]
    if n=='korunka': return [([(-1,.6),(-1,-.5),(-.5,0),(0,-.8),(.5,0),(1,-.5),(1,.6)],True)]
    if n=='zarovka': return [([(.6*math.cos(a),-.3+.6*math.sin(a)) for a in L(.72*pi,2.28*pi,24)]+[(.25,.55),(-.25,.55)],True),([(-.22,.72),(.22,.72)],False),([(-.14,.88),(.14,.88)],False)]
    if n=='domek': return [([(-.8,1),(-.8,-.1),(0,-.85),(.8,-.1),(.8,1)],True),([(-.2,1),(-.2,.4),(.2,.4),(.2,1)],False)]
    if n=='graf': return [([(-1,.7),(-.45,.1),(-.05,.38),(.85,-.65)],False),([(.4,-.68),(.85,-.65),(.86,-.2)],False)]
    if n=='klapka': return [([(-.9,-.2),(.9,-.2),(.9,.9),(-.9,.9)],True),([(-.9,-.28),(-.98,-.68),(.82,-.92),(.9,-.52)],True)]
    if n=='podtrzeni': return [([(x,.1*math.sin(x*9)) for x in L(-1,1,30)],False)]
    raise SystemExit(f'cmaranice: neznamy tvar {n}')
def _cesta(body,zav,rng,ch):
    """rozdeli usecky na kratke kousky a rozechveje je = rucni kresba"""
    b=list(body)+([body[0]] if zav else []); q=[]
    for (x0,y0),(x1,y1) in zip(b,b[1:]):
        k=max(1,int(math.hypot(x1-x0,y1-y0)/.18)); q+=[(x0+(x1-x0)*i/k,y0+(y1-y0)*i/k) for i in range(k)]
    q.append(b[-1]); j=rng.normal(0,ch,(len(q),2))
    if zav: j[-1]=j[0]
    p=skia.Path(); p.moveTo(*(np.array(q[0])+j[0]))
    for i in range(1,len(q)): p.lineTo(*(np.array(q[i])+j[i]))
    return p
def cmaranice(c,e,t,pos):
    """/cmaranice (Doodle Boil): rucne kreslena ikona u hlavy, ktera se 'vari' (prekresli se kazde 3 snimky)"""
    X,Y,G=pos(e,t); a=out5((t-e['od'])/.5); ven=in4((t-(e['do']-.25))/.25)
    if a<=0 or ven>=1: return
    s=e.get('vel',150)*G/2; k=int(t*FPS/e.get('krok',3)); rng=np.random.default_rng(k*7919+zlib.crc32(e['tvar'].encode()))
    c.save(); c.translate(X,Y); c.rotate(e.get('rotace',-8)); c.scale(s,s); c.saveLayerAlpha(None,int(255*(1-ven)))
    T=_tvar(e['tvar']); P=[_cesta(b,z,rng,e.get('chveni',.035)) for b,z in T]
    if e.get('vypln') and T[0][1]:  # srafovani uvnitr prvniho tvaru
        c.save(); c.clipPath(P[0],doAntiAlias=True); hp=skia.Path(); y=-1.3
        while y<1.3: hp.moveTo(-1.3,y+rng.normal(0,.03)); hp.lineTo(1.3,y-.5+rng.normal(0,.03)); y+=.14
        c.drawPath(hp,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=.07,Color=_hex(e['vypln'],230),StrokeCap=skia.Paint.kRound_Cap,PathEffect=skia.TrimPathEffect.Make(0,max(.001,clamp(a*1.2-.2))))); c.restore()
    for p in P:
        pe=skia.TrimPathEffect.Make(0,max(.001,a))
        c.drawPath(p,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=.13,Color=0x55000000,StrokeCap=skia.Paint.kRound_Cap,StrokeJoin=skia.Paint.kRound_Join,PathEffect=pe,MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,.04)))
        c.drawPath(p,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=.085,Color=_hex(e.get('barva','#ffffff')),StrokeCap=skia.Paint.kRound_Cap,StrokeJoin=skia.Paint.kRound_Join,PathEffect=pe))
    c.restore(); c.restore()
_mesh=[]
def obrys(base,a,e,t,K):
    """bily cmarany obrys kolem postavy, ktery se chveje (Doodle Boil)"""
    q=out5((t-e['od'])/.3)*(1-in4((t-(e['do']-.25))/.25))
    if q<=0: return base,a
    w,h=W//2,H//2; m=cv2.resize((a[...,0]>.5).astype(np.uint8),(w,h),interpolation=cv2.INTER_NEAREST); d=e.get('odstup',14)//2; tl=max(2,e.get('tloustka',8)//2)
    el=lambda r:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1)); ring=(cv2.dilate(m,el(d+tl))-cv2.dilate(m,el(d))).astype(np.float32)
    if not _mesh: _mesh.extend(np.meshgrid(np.arange(w,dtype=np.float32),np.arange(h,dtype=np.float32)))
    g=np.random.default_rng(int(t*FPS/e.get('krok',3))); ch=e.get('chveni',3.)
    n=lambda s,k:cv2.resize(g.normal(0,1,s).astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC)*k
    ring=cv2.remap(ring,_mesh[0]+n((14,8),ch)+n((40,22),ch*.5),_mesh[1]+n((14,8),ch)+n((40,22),ch*.5),cv2.INTER_LINEAR)
    ring=cv2.GaussianBlur(cv2.resize(ring,(W,H),interpolation=cv2.INTER_LINEAR),(0,0),.8)[...,None]*q; col=np.array([int(e.get('barva','#ffffff')[i:i+2],16)/255 for i in(1,3,5)])
    return base*(1-ring)+col*ring,a
def _sklotext(c,e,t,pos,maska):
    """/sklo-text (Glass Type): obri text ze skla za hlavou; maska=True kresli jen tvar (pro lom svetla), jinak hrany a lesk"""
    ven=in4((t-(e['do']-.3))/.3); X,Yh,G=pos(e,t); txt=e['text']; pis=e.get('pismo','poppins'); vh=e.get('vaha','black'); pr=e.get('proklad',-.01)
    f=_fnt(pis,vh,100); w100=sum(f.measureText(ch) for ch in txt)+pr*100*(len(txt)-1); V=e.get('vel') or W*e.get('sirka',.9)/w100*100; f=_fnt(pis,vh,V)
    by=Yh+V*e.get('zanor',.4)+e.get('y',0); x=W/2-w100*V/200
    for i,ch in enumerate(txt):
        q=out5((t-e['od']-.05*i)/.6); cw=f.measureText(ch); al=clamp(q*1.5)*(1-ven)
        if al>0:
            yy=by+(1-q)*V*.45
            if maska: c.drawString(ch,x,yy,f,skia.Paint(AntiAlias=True,Color=_argb(al,0xFFFFFF)))
            else:
                c.drawString(ch,x+V*.02,yy+V*.03,f,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=V*.03,Color=_argb(e.get('stin',.3)*al,0),MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,V*.012)))
                c.drawString(ch,x,yy,f,skia.Paint(AntiAlias=True,Shader=skia.GradientShader.MakeLinear([(0,yy-V*.75),(0,yy)],[_argb(e.get('lesk',.45)*al,0xFFFFFF),_argb(0,0xFFFFFF),_argb(.15*al,0xFFFFFF)],[0,.55,1])))
                c.drawString(ch,x,yy,f,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=max(2.,V*e.get('hrana',.011)),Color=_argb(.85*al,0xFFFFFF)))
        x+=cw+pr*V
def sklo_text(c,e,t,pos): _sklotext(c,e,t,pos,False)
_ms=[]
def sklo_text_vypln(base,a,e,t,pos,g):
    """sklenena vypln textu: rozmazany a posunuty zaber pod tvarem pismen, za postavou"""
    if not _ms: _ms.append(skia.Surface(W,H))
    c=_ms[0].getCanvas(); c.clear(0); _sklotext(c,e,t,pos,True); m=_ms[0].toarray(colorType=skia.kRGBA_8888_ColorType)[...,3].astype(np.float32)/255
    w=(m*(1-a[...,0]))[...,None]
    if w.max()<=0: return g
    bl=np.roll(rozmaz(base,e.get('rozostrit',12)),(16,12),(0,1)); col=np.clip(bl*1.15+.08,0,1)
    if e.get('barva'): k=e.get('tint',.3); col=col*(1-k)+np.array([int(e['barva'][i:i+2],16)/255 for i in(1,3,5)],np.float32)*k  # zabarvene sklo
    return np.concatenate([col*w,w],2)+g*(1-w)
def _vylom_r(e,t):
    q=out5((t-e['od'])/.5)*(1-in4((t-(e['do']-.35))/.35)); top=e.get('_top',420); m=e.get('okraj',70)
    return skia.Rect(-30+(m+30)*q,-30+(top+30)*q,W+30-(m+30)*q,H+30-(e.get('spodek',230)+30)*q),8+52*q,q
def vylom_obraz(base,a,e,t,K):
    """/vylom (Frame Break): zaber se zmensi do ramecku na tmavem pozadi, hlava vylomi nad horni hranu"""
    if '_top' not in e: _,y,u=K.hlava(max(0,e['od'])+.3); e['_top']=float(y+u*e.get('pruraz',.35))
    R_,r,q=_vylom_r(e,t)
    if q<=0: return base,a
    ins=_rr_maska(R_,r)[...,None]; bg=rozmaz(base,40)*(1-e.get('ztmavit',.7)); o=base*ins+bg*(1-ins)
    ring=np.clip(_rr_maska(R_.makeOutset(6,6),r+6)[...,None]-ins,0,1)*q; col=np.array([int(e.get('barva','#ffffff')[i:i+2],16)/255 for i in(1,3,5)]); o=o*(1-ring)+col*ring
    ab=a.copy(); ab[int(R_.centerY()):]=0; o=base*ab+o*(1-ab)  # vylomit jen nahoru
    return o,np.maximum(a*ins,ab)
def vylom(c,e,t,pos):
    """ikony reelu uvnitr ramecku (/vylom ig=True)"""
    R_,r,q=_vylom_r(e,t)
    if q<=.3 or not e.get('ig',True): return
    c.save(); c.saveLayerAlpha(None,int(255*clamp((q-.5)*2))); x=R_.right()-62; y=R_.bottom()-430
    st=skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=4,Color=0xF2FFFFFF,StrokeJoin=skia.Paint.kRound_Join)
    p=skia.Path(); T=_tvar('srdce')[0][0]; p.moveTo(x+T[0][0]*24,y+T[0][1]*24)
    for u,v in T[1:]: p.lineTo(x+u*24,y+v*24)
    p.close(); c.drawPath(p,st); c.drawCircle(x,y+105,22,st); p=skia.Path(); p.moveTo(x-22,y+205); p.lineTo(x+24,y+188); p.lineTo(x+4,y+232); p.lineTo(x-2,y+212); p.close(); c.drawPath(p,st)
    for i in range(3): c.drawCircle(x-12+12*i,y+300,4,skia.Paint(AntiAlias=True,Color=0xF2FFFFFF))
    ax,ay=R_.left()+58,R_.bottom()-118; c.drawCircle(ax,ay,24,skia.Paint(AntiAlias=True,Color=0x80FFFFFF)); jm=e.get('jmeno') or '@profil'; jw=_txt(c,jm,ax+38,ay+9,26,'semibold',0xF2FFFFFF)
    c.drawRRect(_rr(skia.Rect(ax+54+jw,ay-20,ax+54+jw+130,ay+20),12),st); _txt(c,e.get('sledovat','Sledovat'),ax+54+jw+65,ay+9,22,'semibold',0xF2FFFFFF,zar='s')
    for i,wd in enumerate((.62,.4)): c.drawRRect(_rr(skia.Rect(R_.left()+36,ay+50+i*26,R_.left()+36+(R_.width()-150)*wd,ay+62+i*26),6),skia.Paint(AntiAlias=True,Color=0x59FFFFFF))
    c.restore(); c.restore()
def _odd_r(e,t):
    q=smooth(clamp((t-e['od'])/e.get('in_s',.8)))*(1-smooth(clamp((t-(e['do']-.5))/.5))); s=1-(1-e.get('meritko',.58))*q
    cx=W/2+e.get('x',150)*q; cy=H/2+e.get('y',-60)*q; return skia.Rect(cx-W*s/2,cy-H*s/2,cx+W*s/2,cy+H*s/2),s,q
def oddaleni_obraz(base,a,e,t,K):
    """/oddaleni (Pullback Reveal): cely zaber odjede do okna aplikace na svetlem pozadi"""
    R_,s,q=_odd_r(e,t)
    if q<=0: return base,a
    M=np.float32([[s,0,R_.left()],[0,s,R_.top()]]); b=cv2.warpAffine(base.astype(np.float32),M,(W,H),flags=cv2.INTER_AREA); m=cv2.warpAffine(a[...,0].astype(np.float32),M,(W,H))[...,None]
    ins=_rr_maska(R_,40*q)[...,None]; col=np.array([int(e.get('pozadi','#F4F1EA')[i:i+2],16)/255 for i in(1,3,5)],np.float32)
    return b*ins+col*(1-ins),m*ins
def oddaleni(c,e,t,pos):
    """okno, bocni panel s kroky a pruh renderu kolem oddaleneho zaberu"""
    R_,s,q=_odd_r(e,t)
    if q<=.05: return
    A=_hex(e.get('barva','#E8E36A')); c.save(); c.saveLayerAlpha(None,int(255*clamp((q-.3)/.7)))
    c.drawRRect(_rr(R_,40*q),skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=2,Color=0x26000000))
    B=skia.Rect(R_.left(),R_.top()-58,R_.right(),R_.top()); c.save(); c.clipRect(B); c.drawRRect(_rr(skia.Rect(B.left(),B.top(),B.right(),B.bottom()+40),22),skia.Paint(AntiAlias=True,Color=0xFFFFFFFF)); c.restore()
    for i,col in enumerate((0xFFFF5F57,0xFFFEBC2E,0xFF28C840)): c.drawCircle(B.left()+30+i*24,B.centerY(),7,skia.Paint(AntiAlias=True,Color=col))
    _txt(c,e.get('soubor','reel.mp4'),B.centerX(),B.centerY()+8,22,'semibold',0x99000000,zar='s')
    kr=e.get('kroky',[])
    if kr:
        P=skia.Rect(40,R_.top()+R_.height()*.16,R_.left()+70,R_.top()+R_.height()*.16+92+len(kr)*62); _stin(c,_rr(P,24),14,26,0x40); c.drawRRect(_rr(P,24),skia.Paint(AntiAlias=True,Color=0xFFFFFFFF))
        c.drawCircle(P.left()+30,P.top()+42,7,skia.Paint(AntiAlias=True,Color=A)); _txt(c,e.get('nadpis','Pracuji na videu'),P.left()+46,P.top()+50,24,'semibold',0x8C000000)
        for i,(tx,ct) in enumerate(kr):
            y=P.top()+100+i*62; cx=P.left()+34
            if t<ct: c.drawRRect(_rr(skia.Rect(cx+30,y-6,cx+30+P.width()*.45,y+6),6),skia.Paint(AntiAlias=True,Color=0x14000000)); c.drawCircle(cx,y,13,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=3,Color=0x26000000)); continue
            hot=t>=ct+.6
            if hot: k=_pop((t-ct-.6)/.3); c.drawCircle(cx,y,15*k,skia.Paint(AntiAlias=True,Color=A)); _fajfka(c,cx,y,17*k,0xFF141414)
            else: c.drawArc(skia.Rect(cx-13,y-13,cx+13,y+13),(t*400)%360,260,False,skia.Paint(AntiAlias=True,Style=skia.Paint.kStroke_Style,StrokeWidth=3,Color=A,StrokeCap=skia.Paint.kRound_Cap))
            q2=out5((t-ct)/.3); c.save(); c.clipRect(skia.Rect(cx+26,y-30,cx+30+(P.width()-70)*q2,y+30)); _txt(c,tx,cx+30,y+9,26,'semibold',0xE6000000 if hot else 0x99000000); c.restore()
    pr=clamp((t-e['od']-.5)/max(.5,e['do']-e['od']-1.)); y=R_.bottom()+34
    c.drawRRect(_rr(skia.Rect(R_.left(),y,R_.right(),y+12),6),skia.Paint(AntiAlias=True,Color=0x1F000000))
    if pr>0: c.drawRRect(_rr(skia.Rect(R_.left(),y,R_.left()+R_.width()*pr,y+12),6),skia.Paint(AntiAlias=True,Color=A))
    _txt(c,e.get('popis','render'),R_.left(),y+50,22,'semibold',0x8C000000); _txt(c,f'{int(pr*100)} %',R_.right(),y+50,22,'bold',0xCC000000,zar='p')
    c.restore(); c.restore()
def pozadi_obraz(base,a,e,t,K):
    """/pozadi (Green Screen): misto pozadi barevny prechod nebo obrazek, postava zustane"""
    q=out5((t-e['od'])/.3)*(1-in4((t-(e['do']-.25))/.25))
    if q<=0: return base,a
    w=(1-a)*q; return base*(1-w)+e['_bg']*w,a
_vt={}
def vertigo_obraz(base,a,e,t,K):
    """/vertigo (dolly zoom): pozadi se vzdaluje nebo priblizuje, postava stoji; misto za postavou se dokresli"""
    p=smooth(clamp((t-e['od'])/max(.1,e['do']-e['od']))); z=1+e.get('zoom',-.15)*p
    if abs(z-1)<1e-3: return base,a
    w,h=W//4,H//4; sm=(cv2.resize(base.astype(np.float32),(w,h),interpolation=cv2.INTER_AREA)*255).clip(0,255).astype(np.uint8); mk=cv2.dilate((cv2.resize(a[...,0].astype(np.float32),(w,h))>.08).astype(np.uint8),np.ones((9,9),np.uint8))
    pl=cv2.resize(cv2.inpaint(sm,mk,5,cv2.INPAINT_TELEA),(W,H),interpolation=cv2.INTER_LINEAR).astype(np.float32)/255; mu=cv2.GaussianBlur(cv2.resize(mk.astype(np.float32),(W,H)),(0,0),6)[...,None]
    full=base*(1-mu)+pl*mu; x,y,u=K.hlava(t); cy=y+u*.8; M=np.float32([[z,0,x*(1-z)],[0,z,cy*(1-z)]])
    bg=cv2.warpAffine(full.astype(np.float32),M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT); return base*a+bg*(1-a),a
OBRAZ={'pozadi':pozadi_obraz,'vertigo':vertigo_obraz,'obrys':obrys,'vylom':vylom_obraz,'oddaleni':oddaleni_obraz}
KAT={'zed':zed,'ui_okno':ui_okno,'telefon':telefon,'cmaranice':cmaranice,'sklo_text':sklo_text,'vylom':vylom,'oddaleni':oddaleni,'checklist':checklist,'graf_cara':graf_cara,'obalka':obalka,'statkarta':statkarta,'sklo':sklo,'jmenovka':jmenovka,'neon':neon,'emoji':emoji,'zavorky':zavorky,'foto':foto,'castice':castice}
def rozmaz(img,s):
    """rychle rozmazani celeho snimku (pres ctvrtinove rozliseni)"""
    if s<.5: return img
    m=cv2.resize(img,(W//4,H//4),interpolation=cv2.INTER_AREA); return cv2.resize(cv2.GaussianBlur(m,(0,0),s/4),(W,H),interpolation=cv2.INTER_LINEAR)
def _rr_maska(R_,r):
    """mekka maska zaobleneho obdelniku pres cely snimek"""
    m=np.zeros((H,W),np.float32); x0,y0=max(0,int(R_.left())),max(0,int(R_.top())); x1,y1=min(W,int(R_.right())+1),min(H,int(R_.bottom())+1)
    if x1<=x0 or y1<=y0: return m
    yy,xx=np.mgrid[y0:y1,x0:x1].astype(np.float32)+.5; cx,cy=R_.centerX(),R_.centerY()
    d=np.hypot(np.maximum(abs(xx-cx)-(R_.width()/2-r),0),np.maximum(abs(yy-cy)-(R_.height()/2-r),0))-r; m[y0:y1,x0:x1]=np.clip(.5-d,0,1); return m
def samolepka_priprav(base,a,e):
    """/samolepka: zmrazeny snimek, postava s bilym obrysem, pozadi ztmavene"""
    m=a[...,0]; k=e.get('obrys',16); ring=cv2.dilate((m>.5).astype(np.uint8),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*k+1,2*k+1))).astype(np.float32)
    ring=np.maximum(cv2.GaussianBlur(ring,(0,0),1.3),m); st=np.dstack([base*m[...,None]+(ring-m)[...,None],ring]).astype(np.float32)
    ys,xs=np.nonzero(m>.5); cx,cy=(xs.mean(),ys.mean()) if len(xs) else (W/2,H/2)
    return dict(st=st,bg=rozmaz(base,e.get('rozostrit',8))*(1-e.get('ztmavit',.35)),sh=cv2.GaussianBlur(ring,(0,0),16),c=(float(cx),float(cy)))
def samolepka(e,t):
    S=e['_st']; a=clamp((t-e['od'])/.32); M=cv2.getRotationMatrix2D(S['c'],e.get('rotace',2.5)*out5(a),1+e.get('zvetseni',.07)*_pop(a))
    st=cv2.warpAffine(S['st'],M,(W,H)); sh=np.roll(cv2.warpAffine(S['sh'],M,(W,H)),18,0)[...,None]
    return st[...,:3]+S['bg']*(1-.55*sh)*(1-st[...,3:]),st[...,3:]
# ---------- kamera
class Kamera:
    """Drzi hlavu vodorovne presne ve stredu obrazu. Kde na to sirka zaberu nestaci, sama priblizi. Texty visi na hlave (rychlejsi tracking)."""
    def __init__(k,plan,clips,raw):
        k.plan,k.clips=plan,clips; n=len(raw); k.hl=raw.copy(); cam=raw.copy(); mn=np.ones(n); i=0; k.zac=set()
        for c in clips:
            a=slice(i,i+c['n']); k.zac.add(i)
            for j,(sh,sc) in enumerate(((2.2,5),(4,9),(14,14))): k.hl[a,j]=gaussian_filter1d(raw[a,j],sh,mode='nearest'); cam[a,j]=gaussian_filter1d(raw[a,j],sc,mode='nearest')
            x=cam[a,0]; mn[a]=gaussian_filter1d(maximum_filter1d(W/2/np.minimum(x,W-x)*1.01,41,mode='nearest'),13,mode='nearest')
            if plan.get('hlava_sirka'): mn[a]=max(1.,plan['hlava_sirka']/max(1.,float(np.median(raw[a,2]))))  # vsichni mluvci stejne velci (prednost pred presnym vystredenim)
            i+=c['n']
        k.cam,k.mn=cam,mn
    def v(k,arr,t):
        x=min(len(arr)-1,max(0,t*FPS)); j=int(x+1e-6); f=max(0,x-j); return arr[j] if j+1>=len(arr) or j+1 in k.zac else arr[j]*(1-f)+arr[j+1]*f
    def zoom(k,t):
        ks=k.plan.get('kamera',[[0,1]]); s=ks[0][1]
        for (t0,s0,*_),(t1,s1,*r) in zip(ks,ks[1:]):
            d=r[0] if r else t1-t0
            if t>=t1-1e-6: s=s1
            elif t>=t1-d: s=s0+(s1-s0)*smooth((t-(t1-d))/d); break
        return s
    def zaklad(k,t,f=None):
        """meritko a posun bez svihu; zoom v planu je nasobek nejmensiho prirezu, ktery udrzi stred"""
        f=t if f is None else f; x,y,_=k.v(k.cam,f); s=k.zoom(t)*k.v(k.mn,f); return s,min(0,max(W-W*s,W/2-s*x)),min(0,max(H-H*s,k.plan.get('hlava_y',520)-s*y))
    def svih(k,t,text=False):
        """svih na strihu; plan.svihy = casy uvnitr zaberu (schova rozmazane misto), pri nich text stoji"""
        for c0 in [c['t0'] for c in k.clips[1:] if c.get('prechod')=='svih']+([] if text else k.plan.get('svihy',[])):
            if c0-.2<=t<c0-1e-6: q=in4((t-c0+.2)/.2); return 1+.35*q,q*760,q*420
            if c0-1e-6<=t<c0+.34: q=1-out5((t-c0)/.34); return 1+.35*q,-q*760,-q*420
        return 1,0,0
    def Ms(k,t,text=False):
        z,x,y=k.svih(t,text)
        for t0,s in k.plan.get('otresy',[]):  # otres pri dopadu: rychle tlumene kmitani
            q=t-t0
            if 0<=q<.4: a=s*(1-q/.4)**2; x+=a*math.sin(q*95); y+=a*.7*math.cos(q*77)
        M=np.array([[z,0,W/2*(1-z)+x],[0,z,H*.4*(1-z)+y],[0,0,1]],float)
        for v in k.plan.get('prechody',[]):  # /vir: otoceni se zoomem pres strih (pred nim se roztaci, po nem dotaci)
            q=(t-v['cas'])/(v.get('delka',.5)/2)
            if v.get('typ')=='vir' and -1<=q<1:
                p=in4(1+q) if q<0 else 1-out5(q); a=math.radians(v.get('uhel',40))*(p if q<0 else -p); s=1+v.get('zoom',.35)*p; ca,sa=math.cos(a)*s,math.sin(a)*s
                M=np.array([[ca,-sa,W/2-ca*W/2+sa*H/2],[sa,ca,H/2-sa*W/2-ca*H/2],[0,0,1]])@M
        return M
    def M(k,t,f=None):  # f = cas trackingu; behem zaverky stoji, aby tracking nerozmazal oblicej
        s,x,y=k.zaklad(t,f); return k.Ms(t)@np.array([[s,0,x],[0,s,y],[0,0,1]],float)
    def hlava(k,t):
        """na obrazovce: stred x, temeno y, sirka hlavy"""
        s,x,y=k.zaklad(t); h=k.v(k.hl,t); return s*h[0]+x,s*h[1]+y,s*h[2]
def main():
    pf=sys.argv[1]; plan=json.load(open(pf,encoding='utf-8')); globals()['PISMO_GRAF']=plan.get('pismo'); root=os.path.dirname(os.path.abspath(pf)); R=lambda p:p if os.path.isabs(p) else os.path.join(root,p)
    still=[float(x) for x in sys.argv[3].split(',')] if '--still' in sys.argv else None
    out=R(plan.get('vystup','vystup')); cache=root+'/.cache'; os.makedirs(out+'/resolve',exist_ok=True); os.makedirs(cache,exist_ok=True)
    clips=plan['klipy']; t=0; ms=[]; hs=[]; rozsah={}
    BEZ=bool(plan.get('bez_masky') or os.environ.get('REEL_BEZ_MASKY')); RY=bool('--rychle' in sys.argv or os.environ.get('REEL_RYCHLE')); Q=1 if RY else 2  # rychle = koncept: mene podsnimku, zaber v 1080p
    if BEZ: print('bez masky (hlava podle obliceje)'); 
    if RY: print('rychly koncept')
    for c in clips: r=rozsah.setdefault(R(c['soubor']),[9e9,0]); r[0]=min(r[0],c['od']); r[1]=max(r[1],c['do']+.1)
    PM=[(e['od']-.08,e['do']+.04) for e in plan['prvky'] if e.get('maska') or e.get('typ') in('samolepka','orbit') or e.get('vrstva')=='vzadu']  # kde je bez plne masky potreba maska
    for c in clips:
        c['n']=round((c['do']-c['od'])*FPS); c['t0']=t; t+=c['n']/FPS; c['soubor']=R(c['soubor']); 
        if BEZ: ms.append(_Castecna(c,[(max(0,round((a-c['t0'])*FPS)),min(c['n'],round((b-c['t0'])*FPS))) for a,b in PM if min(c['n'],round((b-c['t0'])*FPS))>max(0,round((a-c['t0'])*FPS))],cache)); hs.append(hlavy_oblicej(c['soubor'],c['od'],c['n'],cache))
        else: ms.append(maska(c['soubor'],c['od'],c['n'],cache,rozsah[c['soubor']])); hs.append(heads(ms[-1]))
    N=sum(c['n'] for c in clips); T=N/FPS; K=Kamera(plan,clips,np.concatenate(hs))
    els=plan['prvky']; grp={}
    for e in els:
        if e.get('ven')=='blik' or 'blikne' in e: e['do']=math.ceil(e['do']*FPS-1e-6)/FPS
    for e in els: g=grp.setdefault(e.get('skupina',id(e)),[9e9,0,0]); g[0]=min(g[0],e['od']); g[1]=max(g[1],e['do'])
    for g in grp.values(): g[2]=float(np.median([K.hlava(x)[2] for x in np.arange(g[0],min(T,g[1]),.04)]))
    def pos(e,t):
        """x stred postavy, y od temene (vzadu) nebo od brady (vpredu), meritko podle velikosti postavy; vse v px na obrazovce"""
        x,y,u=K.hlava(e['_tp'] if e.get('pevne') else t); G=min(1.35,max(.75,u/e['_u'])); front=e.get('kotva','brada' if e.get('vrstva','vpredu')=='vpredu' else 'temeno')=='brada'; px,py=e.get('posun',(0,0)); qx,qy=e.get('_pp',(0,0)); return x+e.get('x',0)*(out5((t-e['_od2'])/.4) if '_od2' in e else 1)*G+px+qx,y+(1.5*u if front else 0)+(e.get('y',0)+e.get('_s',0))*G+py+qy,G
    for e in els:
        e['_u']=grp[e.get('skupina',id(e))][2]; e['_dy']=0; e['_tp']=max(e['od'],0)+e.get('in_s',.55)  # _tp: kde stoji text, ktery nesleduje mluvciho
        if e.get('typ')=='orbit': e['_imgs']=[obr(R(x)) for x in e['fotky']]; continue
        if e.get('typ') in MG: mg_priprav(e,R); continue
        if e.get('typ')=='karta':
            if e.get('obrazek'): e['_img']=obr(R(e['obrazek']))
            continue
        e['_cnt']={}; e['_b']=sazba({**e,'text':e['sablona'].format(f"{e['pocitat'][1]:,}".replace(',',' '))} if 'pocitat' in e else e); P=[pos(e,x) for x in np.arange(e['od'],min(T,e['do']),.04)]
        k=min((2*min(x,W-x)-110)/(e['_b'][1]*g*1.02) for x,_,g in P)  # vejit se symetricky kolem postavy, nikdy neuhybat do strany
        if k<1 and not e.get('posun'): print(f"{e['text']}: {e['vel']} -> {e['vel']*k:.0f} px"); e['vel']*=k; e['_b']=sazba(e)
        e['_dy']=max(0,max((90+e['vel']*.8*g-y)/g for _,y,g in P))
    for e in els:  # maly radek zastrceny do velkeho slova vlevo nahore
        if 'do_slova' in e:
            o=next(o for o in els if o.get('text')==e['do_slova'] and o.get('skupina')==e.get('skupina')); e['_od2']=o['od']+.03; e['_pp']=o.get('posun',(0,0));  # do te doby stoji uprostred
            e['x']=min(0,-o['_b'][1]/2+e['_b'][1]/2+e.get('odsad',.05)*o['vel']); e['y']=o['y']-o['vel']*e.get('vyska',.7)+e['vel']*e.get('zanor',.16)
    for e in els: e['_s']=max(o['_dy'] for o in els if o is e or (o.get('skupina') and o.get('skupina')==e.get('skupina') and o.get('vrstva')==e.get('vrstva')))
    if '--kontrola' in sys.argv:
        X=np.array([K.hlava(i/FPS) for i in range(N)]); print('hlava od stredu px: prumer %.0f max %.0f'%(abs(X[:,0]-W/2).mean(),abs(X[:,0]-W/2).max()),'| nejvetsi cuknuti px/snimek^2 %.1f'%abs(np.diff(X[:,0],2)).max())
        v=np.hypot(*np.gradient(K.cam[:,:2],axis=0).T); v[[i for z in K.zac for i in(z-1,z) if 0<=i<N]]=0; r=np.where(v>11)[0]
        for g in np.split(r,np.where(np.diff(r)>5)[0]+1) if len(r) else []: print(f'rychly pohyb {g[0]/FPS:.2f}-{g[-1]/FPS:.2f} s, spicka {g[v[g].argmax()]/FPS:.2f}: zkontrolovat ostrost')
        return
    if '--rozlozeni' in sys.argv:  # pro zivy nahled na strance: prvky po rozlozeni + kamera po snimcich
        ok={'_u','_s','_od2','_pp','_id','_dy','_tp'}; cam=[]
        for i in range(N):
            t=i/FPS; z,x,y=K.svih(t,True); h=K.hlava(t); cam.append([round(z,4),round(W/2*(1-z)+x,2),round(H*.4*(1-z)+y,2),*[round(float(v),2) for v in h]])
        json.dump({'els':[{k:v for k,v in e.items() if not k.startswith('_') or k in ok} for e in els],'cam':cam,'T':T},open(sys.argv[sys.argv.index('--rozlozeni')+1],'w',encoding='utf-8'),ensure_ascii=False,default=lambda o:float(o) if hasattr(o,'__float__') else None)
        return
    if '--podklad' in sys.argv:  # lehke video pro zivy nahled: nahore obraz, dole maska postavy, zvuk z klipu
        o=sys.argv[sys.argv.index('--podklad')+1]; w2,h2=540,960; f=0
        p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w2}x{h2*2}','-r',str(FPS),'-i','-','-c:v','libx264','-crf','22','-preset','veryfast','-g','5','-pix_fmt','yuv420p',o+'.v.mp4'],stdin=subprocess.PIPE)
        for c,m in zip(clips,ms):
            for j,fr in enumerate(frames(c['soubor'],c['od'],c['n'],W,H,'rgb24',np.uint8)):
                A=K.M(f/FPS)[:2]; im=cv2.warpAffine(fr,A,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT); ma=np.clip(cv2.warpAffine(np.asarray(m[j],np.float32),A,(W,H)),0,255).astype(np.uint8)
                p.stdin.write(np.concatenate([cv2.resize(im,(w2,h2),interpolation=cv2.INTER_AREA),np.repeat(cv2.resize(ma,(w2,h2),interpolation=cv2.INTER_AREA)[...,None],3,2)]).tobytes()); f+=1
        p.stdin.close(); assert p.wait()==0; a=[]
        for c in clips: a+=['-ss',str(c['od']),'-t',str(c['n']/FPS),'-i',c['soubor']]
        run(['ffmpeg','-v','error','-y','-i',o+'.v.mp4',*a,'-filter_complex',''.join(f'[{i+1}:a:0]' for i in range(len(clips)))+f'concat=n={len(clips)}:v=0:a=1[a]','-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','128k','-movflags','+faststart',o])
        os.remove(o+'.v.mp4'); return
    surf=skia.Surface(W,H)
    def blik(e,f):
        """blikani po celych snimcich: ven='blik' 2x zhasne a zmizi; 'blikne': cas = 3x zhasne a zustane"""
        r=math.ceil(e['do']*FPS-f-1e-6)
        if e.get('ven')=='blik' and r in(2,4): return True
        return 'blikne' in e and f-round(e['blikne']*FPS) in(0,2,4) or luxe_blik(e,f)
    def layer(name,f):
        act=[e for e in els if (e.get('typ')=='orbit' or e.get('vrstva','vpredu')==name) and e['od']-.04<=f/FPS+.04 and f/FPS<e['do']+.04]
        act=[e for e in act if not blik(e,f)]
        if not act: return None
        t=f/FPS; mv=any(e.get('typ')=='orbit' or t<e['od']+max(.36,e.get('in_s',.34)) and e.get('dovnitr','znaky') not in('znaky','strih') or t>e['do']-.24 for e in act) or moving(f); n=(64 if any(e.get('draha',0)>400 and t<e['od']+.16 or e.get('ven') in('zleva','zprava') and t>e['do']-.2 for e in act) else sub(f)) if mv else 1; n=min(n,8) if RY else n; acc=0
        for k in range(n):
            tt=t+(k/n*.8/FPS if n>1 else 0); c=surf.getCanvas(); c.clear(0); c.save(); M=K.Ms(tt,True); c.concat(skia.Matrix(M.flatten().tolist()))
            for e in act: orbit(c,e,t+(tt-t)*.4,name,pos) if e.get('typ')=='orbit' else mg_kresli(c,e,tt,pos) if e.get('typ') in MG else draw(c,e,tt,pos)
            c.restore(); acc=acc+surf.toarray(colorType=skia.kRGBA_8888_ColorType,alphaType=skia.kPremul_AlphaType).astype(np.float32)if hasattr(skia,'kPremul_AlphaType') else 0
        return acc/n/255
    def sub(f): return (6 if RY else 40) if any(-.22<f/FPS-x<.2 for x in [c['t0'] for c in clips[1:] if c.get('prechod')=='svih']+plan.get('svihy',[])) or any(abs(f/FPS-v['cas'])<v.get('delka',.5)/2 for v in plan.get('prechody',[]) if v.get('typ')=='vir') else (3 if RY else 16)
    def moving(f): return (lambda A,B:max(abs((B-A)@[x,y,1])[:2].max() for x in(0,W) for y in(0,H))>5)(K.M(f/FPS),K.M((f+.8)/FPS,f/FPS))
    def warp(img,f,k):
        S=np.diag([1/k,1/k,1.]); n=sub(f) if moving(f) else 1; acc=0
        for j in range(n):
            M=K.M((f+j/n*.8)/FPS,f/FPS)@S; acc=acc+cv2.warpAffine(img,M[:2],(W,H),flags=cv2.INTER_AREA if k==1 else cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        return acc/n
    enc=lambda p,fmt,*a:subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt',fmt,'-s',f'{W}x{H}','-r',str(FPS),'-i','-',*a,p],stdin=subprocess.PIPE)
    tag=['-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709']
    BR=bool(plan.get('bez_resolve') or '--bez-resolve' in sys.argv)  # jen nahled.mp4, bez ProRes pro Resolve (rychlejsi)
    # paralelni render: video se rozdeli na casti (na strizich), kazdou pocita vlastni proces, pak se spoji bez prekodovani
    CAST=[int(x) for x in sys.argv[sys.argv.index('--cast')+1].split('/')] if '--cast' in sys.argv else None
    NV=int(os.environ.get('REEL_VLAKNA',plan.get('vlakna',4 if BEZ else 2))); HOTOVO=False
    if not still and not CAST and NV>1 and N>NV*50:
        for m in ms:  # masky castecne spocitat predem (jednou), procesy si je jen nactou
            if isinstance(m,_Castecna):
                for a,b in m.u: m[a]
        zac=[c['t0']*FPS for c in clips]; hr=[0]+[int(round(min(zac,key=lambda z:abs(z-N*i/NV)))) for i in range(1,NV)]+[N]; hr=sorted(set(hr))
        print(f'paralelni render: {len(hr)-1} casti',flush=True)
        P=[subprocess.Popen([sys.executable,os.path.abspath(__file__),pf,'--cast',f'{a}/{b}/{i}']+[x for x in sys.argv[2:] if x!='--cast']) for i,(a,b) in enumerate(zip(hr,hr[1:]))]
        assert all(p.wait()==0 for p in P),'cast renderu selhala'
        def spoj(jm,cil):
            open(cache+'/casti.txt','w').write(''.join(f"file '{cache}/{jm}_{i}{os.path.splitext(cil)[1]}'\n" for i in range(len(hr)-1)))
            run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',cache+'/casti.txt','-c','copy',cil])
            for i in range(len(hr)-1): os.remove(f'{cache}/{jm}_{i}{os.path.splitext(cil)[1]}')
        spoj('v',cache+'/v.mp4')
        if not BR: spoj('zaklad',out+'/resolve/zaklad_log.mov'); spoj('grafika',out+'/resolve/grafika_alpha.mov')
        HOTOVO=True; eb=eg=ep=None
    if CAST: F0,F1,CI=CAST; cil=lambda jm,x,ext:f'{cache}/{jm}_{CI}{ext}'
    else: cil=lambda jm,x,ext:x
    if not still and not HOTOVO:
        eb=None if BR else enc(cil('zaklad',out+'/resolve/zaklad_log.mov','.mov'),'rgb48le','-vf','scale=out_color_matrix=bt709','-c:v','prores_ks','-profile:v','3','-pix_fmt','yuv422p10le',*tag)
        eg=None if BR else enc(cil('grafika',out+'/resolve/grafika_alpha.mov','.mov'),'rgba64le','-vf','scale=out_color_matrix=bt709','-c:v','prores_ks','-profile:v','4444','-pix_fmt','yuva444p10le','-alpha_bits','16',*tag)
        ep=enc(cil('v',cache+'/v.mp4','.mp4'),'rgb24','-vf','scale=out_color_matrix=bt709','-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p',*tag)
    f=0
    kam=sys.argv[sys.argv.index('--kam')+1] if '--kam' in sys.argv else cache  # kam ulozit snimky z --still
    if still: os.makedirs(kam,exist_ok=True)
    for c,m in ([] if HOTOVO else zip(clips,ms)):
        j0,j1=0,c['n']; f0=f
        if CAST:  # jen snimky teto casti
            j0,j1=max(0,F0-f),min(c['n'],F1-f)
            if j1<=j0: f+=c['n']; continue
            f+=j0
        if still:  # dekodovat jen usek zaberu, kde jsou pozadovane snimky
            js=[round(s*FPS)-f for s in still if 0<=round(s*FPS)-f<c['n']]
            if not js: f+=c['n']; continue
            j0,j1=min(js),max(js)+1; f+=j0
        qz,fmt,dt,mx=(1.,'rgb24',np.uint8,255.) if RY else zdroj(c['soubor']); ww,hh=round(W*qz/2)*2,round(H*qz/2)*2; qz=ww/W  # qz: jinde v smycce se q prepisuje
        for j,fr in enumerate(frames(c['soubor'],c['od']+j0/FPS,j1-j0,ww,hh,fmt,dt),j0):
            if still and f not in {round(s*FPS) for s in still}: f+=1; continue
            base=warp(cv2.GaussianBlur(fr,(3,3),0) if qz>1.05 else fr,f,qz)/mx; mj=m[j]; a=np.zeros((H,W,1),np.float32) if mj is None else np.clip(warp(mj,f,1)/255,0,1)[...,None]
            t=f/FPS
            for e in els:  # /samolepka: zmrazeny snimek s vystrizenou postavou
                if e.get('typ')=='samolepka' and e['od']<=t<e['do']:
                    if '_st' not in e: e['_st']=samolepka_priprav(base,a,e)
                    base,a=samolepka(e,t)
            for e in els:  # efekty, ktere meni samotny zaber (pozadi, vertigo, obrys, vylom, oddaleni)
                if e.get('typ') in OBRAZ and e['od']<=t<e['do']: base,a=OBRAZ[e['typ']](base,a,e,t,K)
            g=np.zeros((H,W,4),np.float32); bk=layer('vzadu',f); fg=layer('vpredu',f)
            for e in els:  # /sklo-text: sklenena vypln pismen za postavou
                if e.get('typ')=='sklo_text' and e['od']<=t<e['do']: g=sklo_text_vypln(base,a,e,t,pos,g)
            if bk is not None:  # postava vrha na grafiku za sebou mekky stin
                st=cv2.GaussianBlur(cv2.resize(a[...,0],(W//4,H//4),interpolation=cv2.INTER_AREA),(0,0),9); st=cv2.resize(np.roll(st,4,0),(W,H))[...,None]; bk[...,:3]*=1-.3*st; g=bk*(1-a)+g*(1-bk[...,3:]*(1-a))
            for e in els:  # rozmazany zaber jako vrstva grafiky: pod sklem (/sklo-graf) a kolem obliceje (/fokus)
                if not e['od']<=t<e['do']: continue
                if e.get('typ')=='sklo': R_,op,s=_sklo_r(e,t); w=(_rr_maska(R_,36*s)*op)[...,None]; bl=rozmaz(base,e.get('rozostrit',30))*1.08
                elif e.get('typ')=='checklist': R_,op,s=_check_r(e,t); w=(_rr_maska(R_,34*s)*op)[...,None]; bl=rozmaz(base,e.get('rozostrit',34))*.9
                elif e.get('typ')=='zavorky' and e.get('rozostrit'): w=(_fokus_vaha(e,t,K)[...,None])*(1-a); bl=rozmaz(base,e['rozostrit'])
                else: continue
                if w.max()>0: g=np.concatenate([np.clip(bl,0,1)*w,w],2)+g*(1-w)
            if fg is not None: g=fg+g*(1-fg[...,3:])
            pl=layer('plne',f)  # celoobrazove karty, b-roll, blesk
            if pl is not None: g=pl+g*(1-pl[...,3:])
            ka=aberace(plan,els,f/FPS)
            if ka: g=rgb_rozklad(g,ka)
            for v in plan.get('prechody',[]):  # /rozostreni: cely obraz se na strihu rozmaze a zaostri
                q=1-abs(t-v['cas'])/(v.get('delka',.4)/2)
                if v.get('typ')=='rozostreni' and q>0: s=v.get('sila',34)*smooth(q); base=rozmaz(base,s); g=rozmaz(g,s)
            pv=np.clip(g[...,:3]+base*(1-g[...,3:]),0,1)
            if still: open(f'{kam}/still_{f/FPS:05.2f}.jpg','wb').write(cv2.imencode('.jpg',(pv[...,::-1]*255).astype(np.uint8))[1].tobytes())
            else:
                if not BR:
                    st=np.concatenate([np.where(g[...,3:]>1e-4,g[...,:3]/np.maximum(g[...,3:],1e-4),0),g[...,3:]],2)
                    eb.stdin.write((np.clip(base,0,1)*65535).astype(np.uint16).tobytes()); eg.stdin.write((np.clip(st,0,1)*65535).astype(np.uint16).tobytes())
                ep.stdin.write((pv*255+.5).astype(np.uint8).tobytes())
            f+=1
        if still or CAST: f=f0+c['n']
    if still: return
    for p in (eb,eg,ep):
        if p: p.stdin.close(); assert p.wait()==0
    if CAST: return
    # ---------- zvuk
    L=int(T*SR); voice=np.zeros(L); fx=np.zeros((L,2)); mus=np.zeros((L,2))
    PZ=bool(plan.get('puvodni_zvuk'))  # zvuk uz je smichany (hotovy strih): nechat, jak je
    vst=np.zeros((L,2))
    for c in clips:
        x=cache+'/a.wav'
        if PZ:
            run(['ffmpeg','-v','error','-y','-ss',str(c['od']),'-t',str(c['n']/FPS),'-i',c['soubor'],'-map','0:a:0','-ac','2','-ar',str(SR),x]); y,_=sf.read(x,always_2d=True); y=y[:c['n']*SR//FPS]; i=int(c['t0']*SR); vst[i:i+len(y)]+=y[:L-i]; continue
        run(['ffmpeg','-v','error','-y','-ss',str(c['od']),'-t',str(c['n']/FPS),'-i',c['soubor'],'-map','0:a:0','-ac','1','-ar',str(SR),'-af','highpass=f=85,afftdn=nr=10:nf=-50,acompressor=threshold=-32dB:ratio=3:attack=8:release=120',x])
        y,_=sf.read(x); y=y[:c['n']*SR//FPS]; n=int(.012*SR); y[:n]*=np.linspace(0,1,n); y[-n:]*=np.linspace(1,0,n); i=int(c['t0']*SR)
        act=np.sqrt(np.convolve(y**2,np.ones(4800)/4800,'same')); lv=np.sqrt((y[act>np.percentile(act,50)]**2).mean()); y=np.tanh(y*(.13/lv)*1.0); voice[i:i+len(y)]+=y[:L-i]
    ev=[list(x) for x in plan.get('zvuky',[])]; videno=set()
    for e in els:
        if e.get('zvuk'): z=e['zvuk']; ev.append([z,e['od']+(.03 if z=='slovo' else .08),*([e['zvuk_db']] if 'zvuk_db' in e else [{'slovo':-21,'vzduch':-19,'nastup':-14,'duraz':-9,'dopad':-10}.get(z,-16)]),e.get('pan',0)])
        fs=([round(e['do']*FPS)-r for r in(5,3,1)] if e.get('ven')=='blik' else [])+[f for f in range(round(e['od']*FPS),round(e['do']*FPS)) if luxe_blik(e,f-1) and not luxe_blik(e,f)][:4]+([round(e['blikne']*FPS)+r for r in(1,3,5)] if 'blikne' in e else [])
        for f in fs:
            if f not in videno: videno.add(f); ev.append(['blik',f/FPS,-22,.25*(-1)**f])
    fx=zvuk.mix(ev,L)
    if plan.get('hudba'): h=plan['hudba']; y,_=sf.read(R(h['soubor']),always_2d=True); mus=zvuk.hudba(y[int(h.get('od',0)*SR):],L,h)
    v2=vst if PZ else np.repeat(voice[:,None],2,1)
    os.makedirs(out+'/resolve',exist_ok=True)
    for n,y in(('hlas',v2),('sfx',fx*plan.get('sfx_hlasitost',1)),('hudba',mus)): sf.write(f'{out}/resolve/{n}.wav',np.clip(y,-1,1),SR,'PCM_24')
    sf.write(cache+'/mix.wav',v2+fx*plan.get('sfx_hlasitost',1)+mus,SR,'FLOAT')
    run(['ffmpeg','-v','error','-y','-i',cache+'/v.mp4','-i',cache+'/mix.wav','-c:v','copy','-af','loudnorm=I=-14:TP=-1.5:LRA=9','-ar','48000','-c:a','aac','-b:a','256k','-movflags','+faststart',out+'/nahled.mp4'])
    run(['ffmpeg','-v','error','-y','-i',out+'/nahled.mp4','-vf',"select='not(mod(n,6))',scale=210:-1,tile=10x5",'-fps_mode','vfr',cache+'/prehled_%02d.jpg'])
    print('hotovo',out,f'{T:.2f}s')
main()
