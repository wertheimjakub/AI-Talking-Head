"""python navrh.py <slozka> [--jen-stranka] - stranka ke schvaleni textu s zivym prehravacem; po 'Ulozit' zapise upravy.json a skonci.
Zivy nahled: prohlizec prehrava lehky podklad (obraz + maska postavy) a texty kresli sam podle rozlozeni z enginu (reel.py --rozlozeni).
Presny snimek z enginu je tlacitko na karte."""
import sys,os,json,subprocess as sp,http.server,socket,webbrowser,html,glob,re,hashlib,shutil,threading
P=os.path.abspath(sys.argv[1]); os.chdir(P); H=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,H); from styl import SABLONY; from cesty import PY,font_soubor,fonty_seznam,utf8; utf8(); os.environ['PYTHONUTF8']='1'  # i plan.py a reel.py v UTF-8
OK=dict(capture_output=True,text=True,encoding='utf-8',errors='replace')
plan=json.load(open('plan.json',encoding='utf-8')); E=[e for e in plan['prvky'] if e.get('_id')]; T=sum(round((k['do']-k['od'])*25) for k in plan['klipy'])/25
U=json.load(open('upravy.json',encoding='utf-8')) if os.path.exists('upravy.json') else {}
N='.cache/nahled'; shutil.rmtree(N,ignore_errors=True); os.makedirs(N); LOCK=threading.Lock()
def cas(e):  # snimek, kdy je text usazeny (po prichodu, pred odchodem)
    a=max(e['od'],0)+e.get('in_s',.55)+.06; b=min(e['do'],T)-e.get('out_s',.32)-.06
    return round(((a+b)/2 if b>a else (max(e['od'],0)+min(e['do'],T))/2)*25)/25
SAB=[('tracking','Tracking – písmena se sjedou'),('count','Count – zvětší se, číslo naběhne'),('follower','Follower – náhodně po písmenech'),('flicker','Flicker – problikne'),('write','Write – vypíše se'),('shine','Shine – záře a lesk'),('slide','Slide – vyjede zdola')]
BAR=[('zluta','žlutá'),('sklo','průhledné sklo'),('bila','bílá'),('ruzova','růžová'),('sklo_teple','teplé sklo'),('vlastni','vlastní barva…')]
PIS=[(f'poppins-{v}{k}',f'Poppins {n}{" kurzíva" if k else ""}') for v,n in(('black','Black'),('extrabold','ExtraBold'),('bold','Bold'),('semibold','SemiBold'),('medium','Medium'),('regular','Regular'),('light','Light')) for k in('','-kurziva')]+[('serif','DM Serif'),('serif-kurziva','DM Serif kurzíva')]+[(f'quicksand-{v}',f'Quicksand {n}') for v,n in(('bold','Bold'),('semibold','SemiBold'),('medium','Medium'),('regular','Regular'),('light','Light'))]
def oz(v): return html.escape(str(v),quote=True)
def sel(n,opts,o,v=None):
    v=o if v is None else v; return f'<select name="{n}" data-o="{oz(o)}">'+''.join(f'<option value="{a}"{" selected" if a==v else ""}>{b}</option>' for a,b in opts)+'</select>'
def num(n,o,v=None,**k): v=o if v is None else v; return f'<input type="number" name="{n}" data-o="{oz(o)}" value="{oz(v)}" '+' '.join(f'{a}="{b}"' for a,b in k.items())+'>'
def rng(n,lab,o,v,a,b,st=1,jed=' %'): v=o if v is None else v; return f'<label class="s">{lab}<input type="range" name="{n}" data-o="{o}" data-j="{jed}" min="{a}" max="{b}" step="{st}" value="{v}"><i>{v}{jed}</i></label>'
def chk(n,lab,o,v=None): v=o if v is None else v; return f'<label><input type="checkbox" name="{n}" data-o="{int(bool(o))}"{" checked" if v else ""}> {lab}</label>'
def pismo(e): return 'quicksand-'+e.get('vaha','bold') if e.get('pismo')=='quicksand' else ('serif' if e.get('pismo')=='serif' else 'poppins-'+e.get('vaha','bold'))+('-kurziva' if e.get('kurziva') else '')
def prk(e): return round(100*e.get('proklad',-.042 if e.get('vaha')=='regular' else -.045 if e.get('barva','').startswith('sklo') else -.03 if e.get('pismo')=='serif' else -.068),1)
def jmeno(e):  # nazev sablony i u prvku, ktere ji nemaji zapsanou (male radky)
    if e.get('sablona_luxe'): return e['sablona_luxe']
    v=e.get('dovnitr'); return {'tracking':'tracking','follower':'follower','flicker':'flicker','psani':'write'}.get(v,'shine' if e.get('zare') else 'slide')
POH=[('0','sleduje mluvčího'),('1','stojí na místě')]
def barva(e): b=e.get('barva','bila'); return (b,'#ffffff',False) if b in dict(BAR) else ('vlastni',b[-7:],b.startswith('sklo'))
def karta(e,u):
    """panel nastaveni jednoho textu"""
    i=oz(e['_id']); g=lambda k,d=None:u.get(k,d); bo,bh,bs=barva(e); mal=bool(e.get('do_slova')); pc=e.get('pocitat') or [0,0]
    return f"""<div class="k{' novy' if e.get('novy') else ''}" data-id="{i}" data-druh="{'male' if mal else 'velke'}" data-in="{e.get('in_s',.55)}" data-out="{e.get('out_s',.32)}">
<div class="hd"><b>{html.escape(e['text'])}</b><span>{'přidaný text' if e.get('novy') else f'{max(0,e["od"]):.1f}–{min(e["do"],T):.1f} s'}{' · malý řádek k „'+html.escape(e['do_slova'])+'“' if mal else ''}</span></div>
<div class="lab">Text</div><input name="text" data-o="{oz(e['text'])}" value="{oz(g('text',e['text']))}">
<div class="lab">Animace</div>{sel("sablona",SAB,jmeno(e),g("sablona"))}{'<i class="pozn">začíná už před videem, po změně animace naběhne od začátku</i>' if e['od']<0 else ''}
<input type="hidden" name="luxe" data-o="{oz(json.dumps(e.get('luxe')))}" value="{oz(g('luxe',json.dumps(e.get('luxe'))))}">{'<div class="lxe"></div>' if e.get('luxe') else ''}
<div class="lab">Pohyb</div>{sel("pevne",POH,'1' if e.get('pevne') else '0',g("pevne"))}
<div class="lab">Písmo</div>{sel("pismo",PIS,pismo(e),g("pismo"))}
<div class="lab">Barva</div><div class="r2">{sel("barva",BAR,barva(e)[0],g("barva"))}<input type="color" name="barva_hex" data-o="{bh}" value="{g('barva_hex',bh)}">{chk("sklo","průhledná",bs,g("sklo"))}</div>
{rng("velikost","Velikost",100,g("velikost"),30,250,5)}{rng("kryti","Krytí",round(e.get('kryti',1)*100),g("kryti"),10,100,5)}
<div class="cnt">{chk("odpocet","Count – číslo naběhne",bool(e.get("pocitat")),g("odpocet"))}<span>od {num("odpocet_od",pc[0],g("odpocet_od"),step=1)} za {num("odpocet_delka",e.get("delka",.6),g("odpocet_delka"),step=.1,min=.2)} s</span><i class="nc">jen u textu s číslem</i></div>
<details><summary>Pokročilé</summary>
<div class="r2">{sel("misto",[("hrud","na hrudi"),("nad","za hlavou")],e["misto"],g("misto")) if e.get("misto") else ""}{sel("vrstva",[("vpredu","před postavou"),("vzadu","za postavou")],e.get("vrstva","vpredu"),g("vrstva"))}</div>
<div class="r2">posun x {num("posun_x",0,g("posun_x"),step=5)} y {num("posun_y",0,g("posun_y"),step=5)}<button class="p c" type="button">na střed</button></div>
{rng("stin","Stín",100,g("stin"),0,250,10)}{rng("proklad","Proklad",prk(e),g("proklad"),-12,12,.1,'')}
<div class="r2">{chk("zare","záře",bool(e.get("zare")),g("zare"))}{chk("lesk","přejíždějící lesk",e.get("vaha")!="regular" and (e.get("lesk") or 0)>-9,g("lesk"))}</div>
<div class="r2">od {num("od",round(e["od"],2),g("od"),step=.04)} do {num("do",round(e["do"],2),g("do"),step=.04)} s</div></details>
<div class="sty"><div class="lab">Styl</div><select class="ms"><option value="">Moje styly…</option></select>
<div class="r2"><button class="p vs" type="button">Použít na všechny {'malé řádky' if mal else 'velké texty'}</button><button class="p us" type="button">Uložit jako můj styl</button></div></div>
<div class="akce"><button class="p hr" type="button">▶ přehrát</button><button class="p ps" type="button">přesný snímek</button>{chk("smazat","smazat",False,g("smazat"))}</div></div>"""
karty=[]; tit=[]
for e in sorted(E,key=lambda e:e['od']):
    u=U.get('prvky',{}).get(e['_id'],{}); g=lambda k,d=None:u.get(k,d)
    if e.get('titulek'):
        tit.append(f'<div class="t" data-id="{oz(e["_id"])}"><span>{max(0,e["od"]):.1f} s</span><input name="text" data-o="{oz(e["text"])}" value="{oz(g("text",e["text"]))}">{chk("smazat","smazat",False,g("smazat"))}</div>'); continue
    karty.append(karta(e,u))
ob=next((e for e in plan['prvky'] if e.get('typ')=='orbit'),None); o=U.get('orbit',{'zapnout':bool(ob),'od':ob['od'] if ob else round(T*.55,1),'do':ob['do'] if ob else round(T*.55+3,1)})
foto=len(glob.glob('fotky/*.[jJ][pP]*[gG]')); ut=U.get('titulky',{}); tt=next((e for e in E if e.get('titulek')),None)
titset=f"""<div class="tset" id="tset"><div class="lab">Animace</div>{sel("sablona",SAB,'slide',ut.get("sablona"))}<div class="lab">Pohyb</div>{sel("pevne",POH,'0',ut.get("pevne"))}<div class="lab">Barva</div><div class="r2">{sel("barva",BAR,"bila",ut.get("barva"))}<input type="color" name="barva_hex" data-o="#ffffff" value="{ut.get('barva_hex','#ffffff')}"></div><div class="lab">Písmo</div>{sel("pismo",PIS,pismo(tt) if tt else 'poppins-regular-kurziva',ut.get("pismo"))}
{rng("velikost","Velikost",100,ut.get("velikost"),50,200,5)}<div class="r2">posun nahoru/dolů {num("posun_y",0,ut.get("posun_y"),step=10)}</div></div>""" if tt else ''
orb=f"""<div class="t"><label><input type="checkbox" id="oz"{" checked" if o.get("zapnout") else ""}{"" if foto>=5 else " disabled"}> zapnout</label> od <input id="oo" size=4 value="{o["od"]}"> do <input id="od" size=4 value="{o["do"]}"> s {"" if foto>=5 else f"<span style='width:auto'>(chybí fotky, je jich {foto}, potřeba aspoň 5)</span>"}</div>"""
FN=fonty_seznam()
from cesty import moje_styly; MOJE=moje_styly(P)  # styly klienta, jinak spolecne
def moje(): return json.load(open(MOJE,encoding='utf-8')) if os.path.exists(MOJE) else {'styly':{},'vychozi':{}}
CFG=json.dumps({'LUXE':json.load(open(H+'/luxe.json',encoding='utf-8')),'T':T,'SAB':SABLONY,'fonty':FN,'moje':moje(),'nove':U.get('nove',[]),'upravy':U},ensure_ascii=False)
page=open(H+'/navrh_sablona.html',encoding='utf-8').read().replace('__TITUL__',html.escape(os.path.basename(P))).replace('__DELKA__',f'{T:.1f}').replace('__T__',str(T)).replace('__KARTY__',''.join(karty)).replace('__TITSET__',titset).replace('__TIT__',''.join(tit)).replace('__ORBIT__',orb).replace('__CFG__',CFG)
open('navrh.html','w',encoding='utf-8').write(page)
def plan_s(stav,o):
    """plan.py s neulozenymi zmenami -> plan_nahled.json (volat pod LOCK)"""
    os.makedirs(o,exist_ok=True); json.dump(stav,open(o+'/upravy.json','w',encoding='utf-8'),ensure_ascii=False)
    r=sp.run([PY,'plan.py'],env={**os.environ,'UPRAVY':o+'/upravy.json','PLAN':'plan_nahled.json'},**OK)
    if r.returncode: raise RuntimeError('Plán se nepovedl: '+r.stderr[-400:])
    if not os.path.exists('plan_nahled.json'): raise RuntimeError('Tohle video má starý plan.py (bez styl.py), náhled úprav s ním nejde. Pusť ho znovu přes /reel.')
def klic(d): return hashlib.md5(json.dumps(d,sort_keys=True).encode()).hexdigest()[:10]
def rozlozeni(stav):
    o=f'{N}/r_{klic(stav)}'
    if not os.path.exists(o+'.json'):
        with LOCK:
            plan_s(stav,o)
            r=sp.run([PY,H+'/reel.py','plan_nahled.json','--rozlozeni',o+'.json'],**OK)
            if r.returncode: raise RuntimeError('Rozložení se nepovedlo: '+r.stderr[-400:])
    return json.load(open(o+'.json',encoding='utf-8'))
def snimek(d):
    """presny snimek z enginu"""
    o=f'{N}/s_{klic(d)}'; f=f"{o}/still_{d['cas']:05.2f}.jpg"
    if not os.path.exists(f):
        with LOCK:
            plan_s(d['stav'],o)
            r=sp.run([PY,H+'/reel.py','plan_nahled.json','--still',f"{d['cas']:.2f}",'--kam',o],**OK)
            if r.returncode: raise RuntimeError('Vykreslení se nepovedlo: '+r.stderr[-400:])
    return {'url':'/'+f}
PK=hashlib.md5(json.dumps([plan['klipy'],plan.get('kamera'),plan.get('svihy')],sort_keys=True).encode()).hexdigest()[:10]; PODKLAD=f'.cache/podklad_{PK}.mp4'; PSTAV={'hotovo':os.path.exists(PODKLAD),'chyba':None}
def podklad():
    if PSTAV['hotovo']: return
    r=sp.run([PY,H+'/reel.py','plan.json','--podklad',PODKLAD],**OK)
    PSTAV.update(hotovo=r.returncode==0,chyba=None if r.returncode==0 else r.stderr[-400:])
class Hd(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def end_headers(self): self.send_header('Cache-Control','no-store'); super().end_headers()
    def js(self,d,code=200):
        b=json.dumps(d,ensure_ascii=False).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def soubor(self,p,typ):
        n=os.path.getsize(p); rg=re.match(r'bytes=(\d*)-(\d*)',self.headers.get('Range',''))
        a,b=(int(rg[1] or 0),int(rg[2] or n-1)) if rg else (0,n-1); b=min(b,n-1)
        self.send_response(206 if rg else 200); self.send_header('Content-Type',typ); self.send_header('Accept-Ranges','bytes'); self.send_header('Content-Length',str(b-a+1))
        if rg: self.send_header('Content-Range',f'bytes {a}-{b}/{n}')
        self.end_headers()
        with open(p,'rb') as f: f.seek(a); self.wfile.write(f.read(b-a+1))
    def do_GET(self):
        p=self.path.split('?')[0]
        if p in('/','/index.html'): self.path='/navrh.html'
        elif p=='/podklad': return self.js({**PSTAV,'url':'/'+PODKLAD})
        elif p.startswith('/font/'):
            n=p[6:-4]
            if re.fullmatch(r'(Poppins|DMSerifText)-\w+',n) and n in FN: return self.soubor(font_soubor(n),'font/ttf')
            return self.send_error(404)
        elif p.endswith('.mp4') and os.path.exists('.'+p): return self.soubor('.'+p,'video/mp4')
        return super().do_GET()
    def do_POST(self):
        d=json.loads(self.rfile.read(int(self.headers['Content-Length'])).decode('utf-8'))
        try:
            if self.path=='/rozlozeni': return self.js(rozlozeni(d['stav']))
            if self.path=='/snimek': return self.js(snimek(d))
            if self.path=='/karta':  # panel pro pridany text
                e=next(e for e in rozlozeni(d['stav'])['els'] if e.get('_id')==d['id']); return self.js({'html':karta(e,{})})
            if self.path=='/styl':  # ulozit vlastni styl, pripadne jako vychozi pro nova videa
                m=moje(); m.setdefault('styly',{})[d['nazev']]=d['pole']
                if d.get('vychozi'): m.setdefault('vychozi',{})[d['vychozi']]=d['nazev']
                json.dump(m,open(MOJE,'w',encoding='utf-8'),ensure_ascii=False,indent=1); return self.js(m)
        except Exception as x: return self.js({'chyba':str(x)})
        json.dump(d,open('upravy.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok'); print('ULOZENO',P,flush=True); HOTOVO.set()
if "--jen-stranka" in sys.argv: sys.exit()
HOTOVO=threading.Event(); threading.Thread(target=podklad,daemon=True).start()
s=socket.socket(); s.bind(('127.0.0.1',0)); port=s.getsockname()[1]; s.close()
srv=http.server.ThreadingHTTPServer(('127.0.0.1',port),Hd); threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{port}/'; print('STRANKA',url,flush=True); os.environ.get('NAVRH_BEZ_OKNA') or webbrowser.open(url)
HOTOVO.wait(); srv.shutdown()
if os.path.exists('plan_nahled.json'): os.remove('plan_nahled.json')
