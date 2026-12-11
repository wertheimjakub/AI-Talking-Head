"""Stavebnice planu. V plan.py: from styl import *; strih(...); prvky; uloz(). Spoustet ve slozce projektu. Priklad: _system/vzor_plan.py"""
import json,glob,re,os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import luxe
from cesty import utf8; utf8()
E=[]; K=[]; Z=[]; S=[]; O=[]; PR=[]; FPS=25; KURZIVA=True
PISMO=None  # 'inter' = cisty styl jako v inspiraci; 'quicksand' = zaoblene (Quicksand); None = Poppins
Y=118  # jedine misto pro Regular text: na hrudi pod bradou
ZOOM_SILA=1.  # nasobek automatickych zoomu kamery (styl klienta: .4 = jemne)
HLAVA_SIRKA=None  # cilova sirka hlavy v px: vsichni mluvci stejne velci (napr. 210); None = priblizit jen kvuli vystredeni
_n=lambda s:re.sub(r'[^\w+%]','',s.lower()); _w=[]
def strih(kusy):
    """[(cast nazvu klipu, od, do[, 'svih'])] v poradi ve videu"""
    P=json.load(open('.cache/prepis.json',encoding='utf-8')); t=0
    for c,od,do,*pr in kusy:
        m=[k for k in P if c in k]; assert len(m)==1,f'{c}: odpovida {m}'
        n=round((do-od)*FPS); K.append(dict(soubor=P[m[0]]['soubor'],od=od,do=do,**({'prechod':pr[0]} if pr else {}))); S.append(t)
        _w.extend((_n(x['w']),round(t+x['s']-od,3),round(t+x['e']-od,3)) for x in P[m[0]]['slova'] if od-.05<=x['s']<do); t+=n/FPS
    S.append(t)
def bez_pauz(c,od,do,prah=19,min_pauza=.14,pred=.05,po=.07):
    """usek klipu bez pauz a nadechu -> kusy pro strih(): vse, co je o vic nez `prah` dB tissi nez rec a trva aspon `min_pauza` s, jde pryc.
    pred/po = kolik ticha nechat pred slovem a za nim. Vychozi pravidlo: pauzy a nadechy vzdy pryc."""
    import numpy as np,soundfile as sf
    P=json.load(open('.cache/prepis.json',encoding='utf-8')); m=[k for k in P if c in k]; assert len(m)==1,f'{c}: odpovida {m}'
    y,sr=sf.read(f'.cache/{m[0]}.wav'); h=sr//100; y=y[:len(y)//h*h]; e=20*np.log10(np.sqrt((y.reshape(-1,h)**2).mean(1))+1e-9)
    a,b=int(od*100),min(len(e),int(do*100)); ref=np.percentile(e[a:b],90); q=e[a:b]<ref-prah; ven=[]; i=0
    while i<len(q):
        if q[i]:
            j=i
            while j<len(q) and q[j]: j+=1
            x0,x1=(a+i)/100,(a+j)/100
            if x1-x0>=min_pauza or i==0 or j==len(q): ven.append((od if i==0 else x0+po,do if j==len(q) else x1-pred))
            i=j
        else: i+=1
    kusy=[]; t0=od
    for x0,x1 in ven:
        if x1-x0>.04:
            if x0-t0>.1: kusy.append((c,round(t0,3),round(x0,3)))
            t0=max(t0,x1)
    if do-t0>.1: kusy.append((c,round(t0,3),round(do,3)))
    print(f'bez pauz: {len(kusy)} kusu, {sum(k[2]-k[1] for k in kusy):.2f}s z {do-od:.2f}s'); return kusy
def _f(text,n,po): m=[x for x in _w if x[0]==_n(text) and x[1]>=po]; assert len(m)>=n,f'slovo {text} v rezu neni'; return m[n-1]
def t(text,n=1,po=-9): return _f(text,n,po)[1]      # zacatek slova ve vyslednem videu; n = kolikaty vyskyt, po = az po case
def konec(text=None,n=1,po=-9): return _f(text,n,po)[2] if text else S[-1]
def strihy(): return S[1:-1]
# sablony z Luxe Title Packu (VBF) -> nastaveni enginu; stejne nazvy nabizi stranka ke schvaleni
SABLONY={'tracking':dict(dovnitr='tracking',ven='tracking'),'follower':dict(dovnitr='follower',ven='tracking'),'flicker':dict(dovnitr='flicker',ven='flicker'),
 'write':dict(dovnitr='psani',ven='psani',pismo='serif',in_s=.45,out_s=.25),'shine':dict(dovnitr='luxe',ven='flicker',pismo='serif',kurziva=True,zare=1),'slide':dict(dovnitr='luxe',ven='luxe'),
 'count':dict(dovnitr='luxe',ven='luxe')}
_STARE={'tracking':'tracking','follower':'follower','flicker':'flicker','psani':'write','luxe':'slide'}
def _luxe(e):
    """nastaveni animace podle Luxe packu (luxe.json) z jednodussich poli prvku"""
    n=e.get('sablona_luxe') or _STARE.get(e.get('dovnitr'))
    if not n: return
    L=luxe.sablona(n)
    if 'in_s' in e: L['in']['delka']=e['in_s']
    if 'out_s' in e: L['out']['delka']=e['out_s']
    if e.get('dovnitr')=='strih': L['in']['on']=0
    if e.get('ven') in('strih','blik'): L['out']['on']=0
    e['luxe']=L
def _sab(n,od): d=dict(SABLONY[n],sablona_luxe=n); d.update(lesk=od+.35) if n=='shine' else None; return d
def p(text,od,do,y,vel,**k):
    assert do>od,(text,od,do)
    if PISMO and 'pismo' not in k: k['pismo']=PISMO
    E.append(dict(text=text,od=od,do=do,y=y,vel=vel,_id=f'{text}@{od:.2f}',**k)); _luxe(E[-1])
def nad(text,od,do,vel,vys=.06,barva='zluta',sablona='tracking',**k):
    """velke slovo za hlavou (hook, hlavni cislo)"""
    p(text,od,do,(.1-vys)*vel,vel,vrstva='vzadu',barva=barva,misto='nad',**{**_sab(sablona,od),**k})
def hook(text,do,vel,slovo_t,barva='zluta',vys=.1,**k):
    """hook za hlavou uz na prvnim snimku, Luxe Shine: lesk a zvuk prijdou na vyslovene slovo"""
    nad(text,-1,do,vel,vys=vys,barva=barva,sablona='shine',**{'dovnitr':'strih','lesk':slovo_t,**k}); Z.append(['duraz',slovo_t+.06,-10])
def hrud(text,od,do,vel,y=0,barva='sklo',sablona='tracking',**k): p(text,od,do,Y+60+vel*.62+y,vel,barva=barva,misto='hrud',**{**_sab(sablona,od),'zvuk':'nastup',**k})
def spolu(m,t1,v,t2,do,vel,mv=82,barva='zluta',sablona='tracking',vyska=None,zanor=None,odsad=.05,**k):
    """maly radek zastrceny vlevo nahore do velkeho slova; zlute ho prekryva, u skla je maly navrchu"""
    gl=barva.startswith('sklo'); sr=sablona=='write'; zanor=(0 if sr else .16 if gl else -.05) if zanor is None else zanor; vyska=(.8 if sr else .7) if vyska is None else vyska; g=dict(skupina=f'{v}{t2}')
    ven=_sab(sablona,t2)['ven']; a=lambda:p(m,t1,do,0,mv,vaha='regular',kurziva=KURZIVA,do_slova=v,vyska=vyska,zanor=zanor,odsad=odsad,dovnitr='luxe',in_s=.45,ven='luxe' if ven in('tracking','psani') else ven,zvuk='vzduch',**g)
    b=lambda:hrud(v,t2,do,vel,barva=barva,sablona=sablona,**{'zvuk':'nastup' if gl else 'duraz',**g,**k})
    (b(),a()) if gl or barva=='bila' else (a(),b())
def titulky(ws,do):
    """[(1-2 slova, cas)], bezna rec na hrudi, Luxe Slide"""
    for i,(w,x) in enumerate(ws): p(w,x,ws[i+1][1] if i+1<len(ws) else do,Y,80,vaha='regular',kurziva=KURZIVA,dovnitr='luxe',in_s=.3,ven='strih',skupina=f't{ws[0][1]}',zvuk='slovo',pan=.15*(-1)**i,titulek=1)
# ---------- motion grafika (popis v STYL.md, kresli reel.py)
def txt(text,vel=120,y=0,od=None,**k):
    """text do karty: y px od stredu obrazovky, od = absolutni cas (jinak postupne po kartě); pocitat=[od,do], sablona='{} let' = cislo nabehne"""
    d=dict(text=text,vel=vel,y=y,**k)
    if od is not None: d['od']=od
    return d
def karta_plna(od,do,texty,pozadi='#6e0f1f',symbol=None,vstup='zoom',vystup='strih',efekty=None,zvuk='dopad',otres=14,**k):
    """celoobrazova karta s typografii (jako v inspiraci): pozadi '#hex' nebo [nahore, dole]; symbol=dict(text='%',vel=1500,kryti=.1) velky v pozadi"""
    E.append(dict(typ='plocha',vrstva='plne',od=od,do=do,pozadi=pozadi,texty=list(texty),symbol=symbol,vstup=vstup,vystup=vystup,in_s=.32,
                  efekty={'zrno':.06,'vinetace':.3} if efekty is None else efekty,zvuk=zvuk,**k))
    if otres: O.append([max(od,0),otres])
def broll(soubor,od,do,video_od=0,texty=(),cb=False,ken=(1.,1.1),vstup='strih',vystup='strih',ztmavit=0,efekty=None,zvuk='svih',**k):
    """zaber pres celou obrazovku (soubor z broll/), pomale najeti ken=(z0,z1), cb = cernobile, ztmavit 0-1 kvuli textu navrch"""
    E.append(dict(typ='plocha',vrstva='plne',video=soubor,video_od=video_od,od=od,do=do,texty=list(texty),cb=cb,ken=list(ken),vstup=vstup,vystup=vystup,ztmavit=ztmavit,
                  efekty={'zrno':.05} if efekty is None else efekty,zvuk=zvuk,**k))
def odznak(text,od,do,pod=None,vel=150,y=0,**k):
    """odznak na hrudi: velky text v ramecku, pod nim maly popisek verzalkami (jako „5 % RULE“)"""
    E.append(dict(typ='odznak',text=text,pod=pod,od=od,do=do,vel=vel,y=Y+60+vel*.62+y,vrstva='vpredu',skupina=f'o{od:.2f}',zvuk='dopad',**k)); O.append([od+.12,10])
def otres(cas,sila=16): O.append([cas,sila])
def blesk(cas,delka=.16,sila=.85,barva='#ffffff'): E.append(dict(typ='blesk',vrstva='plne',od=cas,do=cas+delka,sila=sila,barva=barva))
def trojice(nad_,t1,velke,t2,pod_,t3,do,vel,barva='bila',sablona='tracking',**k):
    """velke slovo na hrudi a male radky nad nim a pod nim (jako „The role of the / TRADITIONAL / mortgage broker“); nad_ nebo pod_ muze byt None"""
    g=dict(skupina=f'3{velke}{t2:.2f}'); yv=Y+60+vel*.62; mv=max(44,vel*.3)
    hrud(velke,t2,do,vel,barva=barva,sablona=sablona,**g,**k)
    if nad_: p(nad_,t1,do,yv-vel*.8,mv,vaha='medium',dovnitr='luxe',in_s=.35,ven='strih',zvuk='vzduch',**g)
    if pod_: p(pod_,t3,do,yv+vel*.12+mv*1.05,mv,vaha='medium',dovnitr='luxe',in_s=.35,ven='strih',zvuk='vzduch',**g)
# ---------- KATALOG (KATALOG.md): jedna funkce = jeden nazev, ktery uzivatel rekne („dej /jmenovka na zacatek“)
def karty_za_rameny(od,do,vlevo,vpravo=None,x=330,y=-60):
    """/karty-za-rameny: vlevo/vpravo=dict(popis='BREZEN',cislo='377K' nebo pocitat=[0,377],sablona='{}K',pod='zhlednuti',stitek='+12 %'); y od brady"""
    for i,(q,s) in enumerate(((vlevo,-1),(vpravo,1))):
        if q: E.append(dict(typ='statkarta',od=od+.25*i,do=do,x=s*x,y=y,rotace=-4*s,faze=1.7*i,vrstva='vpredu',skupina=f'sk{od:.2f}',zvuk='slovo',zvuk_db=-15,**q))
def sklo_graf(od,do,popis,cislo='',pocitat=None,sablona='{}',sloupce=(),y=1270,sirka=820,vyska=380,**k):
    """/sklo-graf: mlecne sklo na hrudi; sloupce=[('Lajky',.4),...] vyska 0-1; y = stred panelu na obrazovce"""
    E.append(dict(typ='sklo',vrstva='vpredu',od=od,do=do,popis=popis,cislo=cislo,**({'pocitat':list(pocitat),'sablona':sablona} if pocitat else {}),sloupce=[list(s) for s in sloupce],y=y,sirka=sirka,vyska=vyska,zvuk='svih',zvuk_db=-16,**k))
def samolepka(od,do,zvetseni=.07,obrys=16,ztmavit=.35,zablesk=True):
    """/samolepka: zamrzly snimek, postava jako samolepka s bilym obrysem (maska jen pro jeden snimek)"""
    E.append(dict(typ='samolepka',vrstva='nic',od=od,do=do,zvetseni=zvetseni,obrys=obrys,ztmavit=ztmavit,zvuk='dopad'))
    if zablesk: blesk(od,.12,.5)
def jmenovka(jmeno,od,do,role=None,x=-170,y=300,barva='#e8643c',vel=1.25,**k):
    """/jmenovka: oranzova sikma cedulka se jmenem a tmavy stitek s roli; x,y od brady"""
    E.append(dict(typ='jmenovka',vrstva='vpredu',jmeno=jmeno,role=role,od=od,do=do,x=x,y=y,barva=barva,vel=vel,zvuk='slovo',zvuk_db=-14,**k))
def text_za_hlavou(text,od,do,vel=520,barva='bila',y=None,**k):
    """/text-za-hlavou: obrovske uzke pismo (Anton) za hlavou; maska se spocita jen pro tenhle usek"""
    p(text,od,do,vel*.62 if y is None else y,vel,vrstva='vzadu',kotva='temeno',pismo='anton',vaha='bold',proklad=0,barva=barva,maska=True,dovnitr='zoom',in_s=.4,ven='strih',stin=.5,misto='nad',zvuk='dopad',**k)
def neon_ikona(ikona,od,do,x=290,y=-260,vel=280,**k):
    """/neon-ikona: domek klic graf procenta kalendar telefon mince dokument cepice kosik; x,y od brady"""
    E.append(dict(typ='neon',vrstva='vpredu',ikona=ikona,od=od,do=do,x=x,y=y,vel=vel,zvuk='blik',zvuk_db=-17,**k))
def ikona_3d(znak,od,do,x=290,y=-150,vel=270,rotace=0,**k):
    """/3d-ikona: barevna ikona (emoji, napr. 🏠 💰 📈 🔑 📄 💳), naskoci a vznasi se; x,y od brady"""
    E.append(dict(typ='emoji',vrstva='vpredu',znak=znak,od=od,do=do,x=x,y=y,vel=vel,rotace=rotace,zvuk='slovo',zvuk_db=-14,**k))
def kombo(male,t1,velke,t2,psane,t3,do,vel=230,barva='bila',**k):
    """/kombo: tenky maly radek + velke tucne kurzivou + psane pismo, prekryvaji se (male nebo psane muze byt None)"""
    g=dict(skupina=f'kb{velke}{t2:.2f}'); yv=Y+60+vel*.62
    p(velke,t2,do,yv,vel,pismo='poppins',vaha='black',kurziva=True,barva=barva,dovnitr='zoom',in_s=.3,ven='strih',proklad=-.04,zvuk='dopad',**g,**k)
    if male: p(male,t1,do,yv-vel*.66,vel*.32,pismo='inter',vaha='light',proklad=-.02,dovnitr='luxe',in_s=.35,ven='strih',x=-vel*.3,zvuk='vzduch',**g)
    if psane: p(psane,t3,do,yv+vel*.36,vel*.62,pismo='script',vaha='bold',proklad=0,dovnitr='psani',in_s=.5,ven='strih',x=vel*.55,zvuk='vzduch',**g)
def fokus(od,do,text=None,rozostrit=34,**k):
    """/fokus: rohove zavorky kolem obliceje a rozmazane pozadi (maska jen pro tenhle usek), volitelne slovo pod nimi"""
    E.append(dict(typ='zavorky',vrstva='vpredu',kotva='temeno',od=od,do=do,rozostrit=rozostrit,maska=True,zvuk='vzduch',**k))
    if text: p(text,od+.12,do,Y+120,96,vaha='regular',dovnitr='luxe',in_s=.35,ven='strih',skupina=f'fk{od:.2f}')
def foto_v_ruce(obrazek,od,do,popis=None,x=300,y=150,sirka=300,pomer=1.4,rotace=6,**k):
    """/foto-v-ruce: plovouci fotka (z fotky/) se zaoblenymi rohy a popiskem; x,y od brady"""
    E.append(dict(typ='foto',vrstva='vpredu',obrazek=obrazek,popis=popis,od=od,do=do,x=x,y=y,sirka=sirka,pomer=pomer,rotace=rotace,zvuk='foto',zvuk_db=-16,**k))
def penize(cas,znak='💵',pocet=16,delka=1.6,**k):
    """/penize: vybuch bankovek (nebo jineho emoji), ktere odletuji a padaji pres obraz"""
    E.append(dict(typ='castice',vrstva='plne',od=cas,do=cas+delka,znak=znak,pocet=pocet,zvuk='svih',**k))
def rozostreni(cas,delka=.4,sila=34):
    """/rozostreni: prechod, cely obraz se rozmaze a zaostri (nejlip na strih)"""
    PR.append(dict(typ='rozostreni',cas=cas,delka=delka,sila=sila)); Z.append(['vzduch',cas-.12,-14])
def vir(cas,delka=.5,uhel=40,zoom=.35):
    """/vir: prechod, otoceni se zoomem pres strih"""
    PR.append(dict(typ='vir',cas=cas,delka=delka,uhel=uhel,zoom=zoom)); Z.append(['svih',cas-.15,-10])
def zablesk(cas,delka=.16,sila=.85,barva='#ffffff'):
    """/zablesk: bily zablesk pres obraz"""
    blesk(cas,delka,sila,barva)
from cesty import moje_styly; MOJE=moje_styly()  # vlastni styly ze stranky (klienta, jinak spolecne); 'vychozi' plati pro nova videa
STYL_POLE=('sablona','pismo','barva','barva_hex','sklo','velikost','kryti','stin','proklad','zare','lesk','pevne','luxe')
def _linked(e): return [o for o in E if o.get('do_slova')==e['text'] and o.get('skupina')==e.get('skupina')]
def _jeden(e,u):
    """jedna uprava jednoho prvku (stejna pravidla jako patch() ve strance); False = smazan"""
    if u.get('smazat'):
        E.remove(e); [E.remove(o) for o in _linked(e)]; return False
    if u.get('text') and u['text']!=e['text']:
        for o in _linked(e): o['do_slova']=u['text']
        e['text']=u['text']
    if u.get('sablona') and u['sablona']!=e.get('sablona_luxe'):
        for k in('dovnitr','ven','pismo','kurziva','zare','lesk','in_s','out_s'): e.pop(k,None)
        if e['od']<0: e['od']=0  # hook zacina pred videem: vybrana animace se ma prehrat na zacatku
        e.update(_sab(u['sablona'],e['od'])); e.pop('lesk',None); _luxe(e)
        if u['sablona']!='shine' and e.get('vaha')!='regular': e['kurziva']=False
        if u['sablona']=='count' and 'odpocet' not in u: u={**u,'odpocet':True}
    if isinstance(u.get('luxe'),str) and u['luxe'].startswith('{'): u={**u,'luxe':json.loads(u['luxe'])}
    if isinstance(u.get('luxe'),dict) and e.get('luxe'): e['luxe']=luxe._slouc(e['luxe'],u['luxe'])  # podrobne nastaveni animace ze stranky
    if u.get('misto') and u['misto']!=e.get('misto') and e.get('misto'):
        e['misto']=u['misto']; V=e['vel']
        if u['misto']=='nad': e['vrstva']='vzadu'; e['y']=.04*V
        else: e['vrstva']='vpredu'; e['y']=Y+60+V*.62
        for o in _linked(e): o['vrstva']=e['vrstva']; o['kotva']='temeno' if u['misto']=='nad' else 'brada'
    if u.get('barva')=='vlastni': e['barva']=('sklo' if u.get('sklo') else '')+u.get('barva_hex','#ffffff')
    elif u.get('barva'): e['barva']=u['barva']
    f=lambda k:u.get(k) not in (None,'')
    if f('velikost'): e['vel']*=float(u['velikost'])/100
    if f('posun_x') or f('posun_y'): e['posun']=[float(u.get('posun_x') or 0),float(u.get('posun_y') or 0)]
    if f('stin'): e['stin']=float(u['stin'])/100
    if f('proklad'): e['proklad']=float(u['proklad'])/100
    if 'zare' in u: e['zare']=1 if u['zare'] else 0
    if 'lesk' in u:
        if e.get('luxe'): e['luxe']['lesk']['on']=1 if u['lesk'] else 0
        else: e['lesk']=e['od']+.22 if u['lesk'] else -99
    if u.get('pevne') in('0','1'):  # 1 = text stoji na miste, nesleduje mluvciho
        e['pevne']=u['pevne']=='1'
        for o in _linked(e): o['pevne']=e['pevne']
    if u.get('vrstva') in('vpredu','vzadu'):
        e['vrstva']=u['vrstva']
        for o in _linked(e): o['vrstva']=e['vrstva']
    if f('od'):
        d=float(u['od'])-e['od']; e['od']+=d
        if isinstance(e.get('lesk'),(int,float)) and e['lesk']>-9: e['lesk']+=d
    if f('do'): e['do']=max(float(u['do']),e['od']+.2)
    if u.get('pismo'):  # 'poppins-bold', 'poppins-bold-kurziva', 'poppins-medium', 'serif', 'serif-kurziva'
        q=u['pismo'].split('-'); e['pismo']=q[0] if q[0] in('serif','quicksand','inter') else 'poppins'; e['kurziva']='kurziva' in q
        if q[0]!='serif': e['vaha']=q[1]
    if f('kryti'): e['kryti']=float(u['kryti'])/100
    m=re.search(r'\d{1,3}(?:[  ]\d{3})+|\d+',e['text'])  # i '4 500 000'
    if m and (u.get('odpocet') or (u.get('odpocet') is None and 'pocitat' in e and (f('odpocet_od') or f('odpocet_delka')))):
        e['sablona']=e['text'][:m.start()]+'{}'+e['text'][m.end():]; e['pocitat']=[int(float(u.get('odpocet_od') or (e.get('pocitat') or [0])[0])),int(re.sub(r'\D','',m.group()))]; e['delka']=float(u.get('odpocet_delka') or e.get('delka',.6))
    elif u.get('odpocet') is False: e.pop('pocitat',None)
    return True
def _uprav():
    """1) moje vychozi styly (moje_styly.json), 2) nove texty a zmeny ze stranky ke schvaleni (upravy.json)"""
    M=json.load(open(MOJE,encoding='utf-8')) if os.path.exists(MOJE) else {}
    for druh,jm in (M.get('vychozi') or {}).items():
        st=(M.get('styly') or {}).get(jm)
        if not st: continue
        for e in list(E):
            if e.get('_id') and not e.get('titulek') and not e.get('typ') and ('male' if e.get('do_slova') else 'velke')==druh and e in E: _jeden(e,{k:v for k,v in st.items() if k in STYL_POLE})
    F=os.environ.get('UPRAVY','upravy.json')  # stranka pro zivy nahled podstrci docasny soubor
    U=json.load(open(F,encoding='utf-8')) if os.path.exists(F) else {}
    for n in U.get('nove',[]):  # texty pridane na strance
        hrud(n.get('text','Nový text'),float(n['od']),float(n['do']),float(n.get('vel',170))); E[-1]['_id']=n['id']; E[-1]['novy']=1
    ids={e.get('_id'):e for e in E}
    for i,u in U.get('prvky',{}).items():
        e=ids.get(i)
        if not e: print('!! uprava pro neznamy prvek',i); continue
        if e in E: _jeden(e,u)
    t=U.get('titulky') or {}
    for e in E:
        if not e.get('titulek'): continue
        if t.get('barva')=='vlastni': e['barva']=t.get('barva_hex','#ffffff')
        elif t.get('barva'): e['barva']=t['barva']
        if t.get('velikost') not in(None,''): e['vel']*=float(t['velikost'])/100
        if t.get('posun_y') not in(None,''): e['posun']=[0,float(t['posun_y'])]
        if t.get('sablona'):
            for k in('dovnitr','ven','in_s','out_s'): e.pop(k,None)
            e.update({k:v for k,v in _sab(t['sablona'],e['od']).items() if k in('dovnitr','ven','in_s','out_s')}); e['sablona_luxe']=t['sablona']; e['in_s']=.3; _luxe(e)
        if t.get('pevne') in('0','1'): e['pevne']=t['pevne']=='1'
        if t.get('pismo'): q=t['pismo'].split('-'); e['pismo']=q[0] if q[0] in('serif','quicksand','inter') else 'poppins'; e['kurziva']='kurziva' in q; q[0]!='serif' and e.update(vaha=q[1])
    o=U.get('orbit')
    if o and o.get('zapnout') and not any(e.get('typ')=='orbit' for e in E):
        try: orbit(float(o['od']),float(o['do']))
        except AssertionError as x: print('!! orbit vynechan:',x)
    if o and not o.get('zapnout'): E[:]=[e for e in E if e.get('typ')!='orbit']
def karty(do,vlevo,vpravo=None):
    """(ikona spendlik/pudorys/graf nebo cesta k obrazku napr. fotky/logo.png, cas); soumerne vedle hlavy"""
    for q,s in((vlevo,-1),(vpravo,1)):
        if q: E.append(dict(typ='karta',**{'obrazek' if '.' in q[0] else 'ikona':q[0]},od=q[1],do=do,x=s*312,y=95,vel=226,rotace=s*5,zvuk='slovo',zvuk_db=-17,vrstva='vzadu',skupina=f'k{do}',dovnitr='pop'))
def orbit(od,do):
    """JEN kdyz si ho uzivatel vyslovne vyzada"""
    f=sorted(glob.glob('fotky/*.jpg')+glob.glob('fotky/*.JPG')); f=sorted({x.lower():x for x in f}.values())[:8]; assert len(f)>=5,'na orbit je potreba aspon 5 fotek'
    E.append(dict(typ='orbit',fotky=f,od=od,do=do,vel=250,pomer=1.15,polomer=430,y=400,otacky=.2)); Z.extend(['foto',od+.12+.2*i,-20-i,.4*(-1)**(i+1)] for i in range(3))
def _hudba(h):
    """'auto' = prvni skladba v _system/hudba; None = bez hudby"""
    d=os.path.join(os.path.dirname(os.path.abspath(__file__)),'hudba')
    if h=='auto': f=sorted(x for x in glob.glob(d+'/*') if x.lower().endswith(('.wav','.mp3','.flac'))); h=os.path.basename(f[0]) if f else None
    if h and not os.path.exists(os.path.join(d,h)): print('!! hudba',h,'chybi v _system/hudba, video bude bez hudby'); h=None
    if not h: print('(bez hudby)')
    return h
def uloz(kamera=None,svihy=(),zvuky=(),hudba='auto',nastup=12.21,beat=.766,maska=False,puvodni_zvuk=False,bez_resolve=True,sfx_hlasitost=1.):  # vychozi = nejrychlejsi: maska jen kde je potreba, bez Resolve
    """puvodni_zvuk = hotovy strih se smichanym zvukem (hudba, sfx strihace) se necha beze zmeny; bez_resolve = jen nahled.mp4 (rychlejsi); sfx_hlasitost = nasobek zvuku enginu"""
    """kamera a prubeh hudby se odvodi z prvku; kamera=[[cas,zoom,delka],...] je rucni prepis. nastup = cas ve skladbe, kde naskoci (podle skladby)"""
    _uprav(); hudba=_hudba(hudba)
    T=S[-1]; big=sorted((e for e in E if e.get('text') and e.get('vaha')!='regular'),key=lambda e:e['od']); cuts=strihy()
    if kamera is None:
        kamera=[[0,1.1],[1.2,1.0,.9]]; last=1.2; z=1.
        for i,e in enumerate(x for x in big if x['od']>1.2):
            a,b=e['od'],min(e['do'],T)
            if a<last+.05: continue
            z=1. if e.get('vrstva')=='vzadu' else min(1.34,z+.09) if z>1 and a-last<.9 else 1.12
            kamera+=[[a,kamera[-1][1]],[a+.3,z,.3],[max(b,a+.32),z+.02]]; last=max(b,a+.32)
            if z>1 and not any(0<=x['od']-last<.9 for x in big) and last+.5<T: kamera+=[[last+.5,1.02,.5]]; last+=.5
        for c in cuts:  # na strihu skok na jiny zoom
            pre=[k for k in kamera if k[0]<c-.001]; post=[k for k in kamera if k[0]>c+.4]; kamera=pre+[[c-.0002,pre[-1][1]],[c-.0001,1.1 if pre[-1][1]<1.08 else 1.0,.0001]]+post  # skok tesne PRED strihem, jinak se 1. snimek zdvoji
    if ZOOM_SILA!=1: kamera=[[k[0],round(1+(k[1]-1)*ZOOM_SILA,4),*k[2:]] for k in kamera]
    sv=[S[i] for i,k in enumerate(K) if k.get('prechod')=='svih']; D=next((c for c in sv if 3<c<nastup),None) or next((e['od'] for e in big if 3<e['od']<nastup),min(6,T/2))
    ev=[['riser',D-.02,-15],['dopad',D+.04,-10]]+[['svih',c,-9] for c in sv]+[['svih',c,-14] for c in svihy]+Z+list(zvuky); hits=[e['od'] for e in big if e.get('zvuk')=='dopad' and e['od']>D+1]
    pr=[[0,-3,.15],[max(.5,D-.62),-2,.45],[D-.5,-14,0],[D-.02,-20,0],[D+.02,1,1]]
    for h in hits:
        if h-pr[-1][0]>1: pr+=[[h-.27,1,1],[h-.2,-22,0],[h,-22,0],[h+.04,2,1]]
    pr.append([max(T,pr[-1][0]+.1),1,1])
    json.dump(dict(vystup='vystup',pismo=PISMO,hlava_sirka=HLAVA_SIRKA,puvodni_zvuk=puvodni_zvuk,bez_resolve=bez_resolve,sfx_hlasitost=sfx_hlasitost,bez_masky=not maska,otresy=O,prechody=PR,klipy=K,kamera=kamera,svihy=list(svihy),zvuky=ev,hudba=dict(soubor=os.path.join(os.path.dirname(os.path.abspath(__file__)),'hudba',hudba),od=round(nastup-D,3),db=-31,prubeh=pr) if hudba else None,prvky=E),open(os.environ.get('PLAN','plan.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print(f'{T:.2f}s, {len(E)} prvku, hudba naskoci v {D:.2f}'); b=sorted((e['od'],e['do'],e['text'],e.get('skupina')) for e in E if e.get('text') and e.get('vaha')!='regular' and e.get('vrstva')!='vzadu')
    for x,y in zip(b,b[1:]):
        if y[0]<x[1]-.02 and not (x[3] and x[3]==y[3]): print('!! prekryv velkych slov',x[:3],y[:3])
# ---------- efekty podle inspirace „17 video effects“ (inspirace/efekty_17)
def checklist(od,do,nadpis,polozky,y=110,vel=.85,sirka=860,barva='#E8E36A',cesky=True,**k):
    """/checklist: matne sklo nahore; polozky=[('Text',cas_zobrazeni[,cas_odskrtnuti])], bez casu odskrtnuti se odskrtne pred dalsi polozkou; y = horni okraj panelu"""
    E.append(dict(typ='checklist',vrstva='vpredu',od=od,do=do,nadpis=nadpis,polozky=[list(p) for p in polozky],y=y,vel=vel,sirka=sirka,barva=barva,cesky=cesky,zvuk='svih',zvuk_db=-17,**k))
    for p in polozky: Z.append(['slovo',(p[2] if len(p)>2 else None) or p[1]+.02,-17])
def graf_cara(od,do,hodnoty=(.1,.12,.15,.2,.45,.75,1.),popisky=('Po','Út','St','Čt','Pá','So','Ne'),stitek=None,stitek_bod=None,y=330,vyska=470,delka=1.6,barva='#F2EE6E',ztmavit=.5,**k):
    """/graf-cara: mrizka a svitici cara grafu ZA HLAVOU (hlava ji prekryva); hodnoty 0-1; stitek='RŮST' na bodu stitek_bod (index)"""
    E.append(dict(typ='graf_cara',vrstva='vzadu',maska=True,od=od,do=do,hodnoty=list(hodnoty),popisky=list(popisky),stitek=stitek,stitek_bod=len(hodnoty)-3 if stitek_bod is None else stitek_bod,y=y,vyska=vyska,delka=delka,barva=barva,ztmavit=ztmavit,zvuk='vzduch',**k))
def obalka(text,od,do,vel=None,sirka=.86,proklad=.14,barva='#ffffff',ramecek=True,**k):
    """/obalka (Cover Story): obri patkovy nadpis jako na obalce casopisu ZA HLAVOU, pismena vyjedou zespodu, tenky ramecek kolem obrazu"""
    E.append(dict(typ='obalka',vrstva='vzadu',maska=True,kotva='temeno',od=od,do=do,text=text,vel=vel,sirka=sirka,proklad=proklad,barva=barva,ramecek=ramecek,zvuk='dopad',**k))
# ---------- dalsi efekty z inspirace (efekty_17); vzhled a pouziti v KATALOG.md
def zed(od,do,karty,styl='papir',rozestup=.12,sloupce=3,y0=110,y1=1050,vel=34,ztmavit=.35,barva='#E8E36A',**k):
    """/zed (Headline Wall, Couch Wall): ZA postavou se po jedne objevi karty; karty=['Titulek',('Text','1,2M'),'fotky/x.jpg']; styl 'papir' = vystrizky titulku, 'post' = tmave prispevky"""
    E.append(dict(typ='zed',vrstva='vzadu',maska=True,od=od,do=do,karty=[list(x) if isinstance(x,tuple) else x for x in karty],styl=styl,rozestup=rozestup,sloupce=sloupce,y0=y0,y1=y1,vel=vel,ztmavit=ztmavit,barva=barva,zvuk='vzduch',**k))
    for i in range(min(4,len(karty))): Z.append(['slovo',od+.06+rozestup*i,-22])
def ui_okno(od,do,nadpis='',psani='',psani_od=None,obrazky=(),pocet=5,stitek=None,stitek_od=None,napoveda='Napiš zprávu…',y=90,barva='#E8E36A',pozadi='#F6F3EE',**k):
    """/ui-okno (UI World): svetle okno aplikace v horni casti ZA postavou; rada nahledu (obrazky nebo sede), stitek se zvyraznovacem, pole kam se pise 'psani'"""
    E.append(dict(typ='ui_okno',vrstva='vzadu',maska=True,od=od,do=do,nadpis=nadpis,psani=psani,psani_od=od+1.2 if psani_od is None else psani_od,obrazky=list(obrazky),pocet=max(pocet,len(obrazky)),stitek=stitek,stitek_od=od+.9 if stitek_od is None else stitek_od,napoveda=napoveda,y=y,barva=barva,pozadi=pozadi,zvuk='svih',**k))
def telefon(od,do,zpravy,aplikace='Asistent',tlacitko=None,tlacitko_od=None,x=300,y=330,sirka=330,barva='#E8E36A',rotace=4,**k):
    """/telefon (Phone Mockup): telefon vedle hlavy s chatem; zpravy=[('text',cas,'on'|'ja')]; x,y od temene"""
    E.append(dict(typ='telefon',vrstva='vzadu',maska=True,kotva='temeno',od=od,do=do,zpravy=[list(z) for z in zpravy],aplikace=aplikace,tlacitko=tlacitko,tlacitko_od=(zpravy[-1][1]+.6 if zpravy else od+1) if tlacitko_od is None else tlacitko_od,x=x,y=y,sirka=sirka,barva=barva,rotace=rotace,zvuk='svih',**k))
    for z in zpravy: Z.append(['slovo',z[1]+.02,-20])
def cmaranice(tvar,od,do,x=280,y=-60,vel=150,barva='#ffffff',vypln=None,obrys=True,obrys_barva='#ffffff',rotace=-8,**k):
    """/cmaranice (Doodle Boil): rucne kreslena ikona u hlavy, ktera se chveje; obrys=True prida bily cmarany obrys kolem postavy
    tvary: srdce hvezda sipka blesk smajlik otaznik vykricnik korunka zarovka domek graf klapka podtrzeni; vypln='#ff7aa8' = srafovani"""
    E.append(dict(typ='cmaranice',vrstva='vzadu',maska=True,kotva='temeno',od=od,do=do,tvar=tvar,x=x,y=y,vel=vel,barva=barva,vypln=vypln,rotace=rotace,zvuk='vzduch',**k))
    if obrys: E.append(dict(typ='obrys',vrstva='nic',maska=True,od=od,do=do,barva=obrys_barva))
def sklo_text(text,od,do,sirka=.9,vel=None,y=0,zanor=.4,vaha='black',rozostrit=12,**k):
    """/sklo-text (Glass Type): obri text ze skla ZA hlavou (pres nej je videt rozmazany zaber), pismena vyjedou zespodu"""
    E.append(dict(typ='sklo_text',vrstva='vzadu',maska=True,kotva='temeno',od=od,do=do,text=text,sirka=sirka,vel=vel,y=y,zanor=zanor,vaha=vaha,rozostrit=rozostrit,zvuk='dopad',**k))
def vylom(od,do,okraj=70,spodek=230,pruraz=.35,ztmavit=.7,barva='#ffffff',ig=True,jmeno=None,**k):
    """/vylom (Frame Break): zaber se zmensi do ramecku telefonu na tmavem pozadi a hlava z nej vylomi nahoru; ig = ikony reelu, jmeno='@ucet'"""
    E.append(dict(typ='vylom',vrstva='vpredu',maska=True,od=od,do=do,okraj=okraj,spodek=spodek,pruraz=pruraz,ztmavit=ztmavit,barva=barva,ig=ig,jmeno=jmeno,zvuk='svih',**k))
def oddaleni(od,do,meritko=.58,x=150,y=-60,soubor='reel.mp4',kroky=(),nadpis='Pracuji na videu',popis='render',pozadi='#F4F1EA',barva='#E8E36A',**k):
    """/oddaleni (Pullback Reveal): zaber odjede do okna aplikace; kroky=[('Přepis',cas),...] se v bocnim panelu odskrtavaji, dole se plni pruh"""
    E.append(dict(typ='oddaleni',vrstva='vpredu',maska=True,od=od,do=do,meritko=meritko,x=x,y=y,soubor=soubor,kroky=[list(x_) for x_ in kroky],nadpis=nadpis,popis=popis,pozadi=pozadi,barva=barva,zvuk='svih',**k))
    for s_ in kroky: Z.append(['slovo',s_[1]+.62,-21])
def pozadi(od,do,barvy=('#5B2EE0','#14093F'),obrazek=None,**k):
    """/pozadi (Green Screen): misto pozadi barevny prechod nebo obrazek, postava zustane; hodi se s /ui-okno nebo /telefon za postavou"""
    E.append(dict(typ='pozadi',vrstva='nic',maska=True,od=od,do=do,barvy=list(barvy),obrazek=obrazek,zvuk='svih',**k))
def vertigo(od,do,zoom=-.15,**k):
    """/vertigo (dolly zoom): pozadi se vzdaluje (zoom<0) nebo blizi (zoom>0), postava stoji; 1-2 s pod dulezitou vetou"""
    E.append(dict(typ='vertigo',vrstva='nic',maska=True,od=od,do=do,zoom=zoom,zvuk='vzduch',**k))
