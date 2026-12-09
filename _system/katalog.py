"""Ukazky z katalogu motion grafiky (KATALOG.md) na kratkem kusu testovaciho klipu.
python katalog.py <slozka projektu> <nazev|vse> [--still]   ->  <projekt>/katalog/<nazev>.mp4 (nebo snimky .jpg)
Klip a usek: promenne KLIP, OD, DO nize (vychozi test/IMG_6147, 7,9-13,0 s)."""
import sys,os,json,subprocess,shutil
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from cesty import PY,utf8; utf8()
KLIP,OD,DO='IMG_6147',7.9,13.0

def ukazky(s):
    """nazev -> funkce, ktera prida prvky (s = modul styl po strihu)"""
    t=s.t; R=s.strihy(); cut=R[0] if R else 2.4; T=s.S[-1]
    return {
     'karty-za-rameny':lambda:s.karty_za_rameny(t('hypotéku'),T,dict(popis='hypotéka',pocitat=[0,30],sablona='{} let',pod='splatnost',stitek='běžně'),dict(popis='možnost',cislo='dřív',pod='splatit',stitek='mimořádné splátky')),
     'sklo-graf':lambda:s.sklo_graf(t('hypotéku'),T,'Doba splácení',pocitat=[0,30],sablona='{} let',sloupce=[('rok 1',.15),('rok 10',.4),('rok 20',.7),('rok 30',1)]),
     'samolepka':lambda:s.samolepka(t('hypotéku'),t('hypotéku')+1.8),
     'jmenovka':lambda:s.jmenovka('Jméno',t('si'),T,role='tvoje role'),
     'text-za-hlavou':lambda:s.text_za_hlavou('30 LET',t('30')-.05,T),
     'neon-ikona':lambda:(s.neon_ikona('domek',t('hypotéku'),T),s.neon_ikona('kalendar',t('30'),T,x=-290,y=-200,vel=240)),
     '3d-ikona':lambda:(s.ikona_3d('🏠',t('hypotéku'),T),s.ikona_3d('💰',t('splácat'),T,x=-280,y=-60,rotace=-8)),
     'kombo':lambda:s.kombo('si vezme',t('si'),'Hypotéku',t('hypotéku'),'na 30 let',t('na'),t('automaticky')),
     'fokus':lambda:s.fokus(t('automaticky'),T,text='automaticky'),
     'foto-v-ruce':lambda:s.foto_v_ruce('katalog/ukazka.jpg',t('hypotéku'),T,popis='30 let'),
     'penize':lambda:s.penize(t('automaticky')),
     'rozostreni':lambda:s.rozostreni(cut),
     'vir':lambda:s.vir(cut),
     'zablesk':lambda:(s.zablesk(t('30')),s.otres(t('30'),16)),
    }

def postav(projekt,nazev):
    os.chdir(projekt); import styl as s
    s.strih(s.bez_pauz(KLIP,OD,DO)); U=ukazky(s)
    if nazev not in U: raise SystemExit(f'neznamy nazev {nazev}; jsou: {", ".join(U)}')
    U[nazev](); os.makedirs('katalog/plany',exist_ok=True); os.environ['PLAN']=f'katalog/plany/{nazev}.json'; s.uloz(maska=False,hudba=None)
    P=json.load(open(os.environ['PLAN'],encoding='utf-8')); P['vystup']=os.path.abspath(f'katalog/_{nazev}')
    for e in P['klipy']+P['prvky']:  # plan lezi v katalog/plany: cesty absolutne
        for k in('soubor','obrazek','video'):
            if isinstance(e.get(k),str) and not os.path.isabs(e[k]): e[k]=os.path.abspath(e[k])
    json.dump(P,open(os.environ['PLAN'],'w',encoding='utf-8'),ensure_ascii=False)
    return s.S[-1]

if __name__=='__main__':
    projekt=os.path.abspath(sys.argv[1]); nazev=sys.argv[2]; still='--still' in sys.argv
    os.makedirs(os.path.join(projekt,'katalog'),exist_ok=True)
    if nazev=='vse':
        os.chdir(projekt); import styl as s; s.strih(s.bez_pauz(KLIP,OD,DO)); jm=list(ukazky(s))
        for n in jm: subprocess.run([PY,os.path.abspath(__file__),projekt,n]+(['--still'] if still else []))
        sys.exit()
    if nazev=='foto-v-ruce' and not os.path.exists(f'{projekt}/katalog/ukazka.jpg'):  # ukazkova fotka = snimek z klipu
        subprocess.run(['ffmpeg','-v','error','-y','-ss','25','-i',f'{projekt}/raw footage/{KLIP}.mov','-frames:v','1','-vf','scale=600:-2',f'{projekt}/katalog/ukazka.jpg'],check=True)
    T=postav(projekt,nazev); pf=f'{projekt}/katalog/plany/{nazev}.json'
    if still:
        d=f'{projekt}/katalog/snimky_{nazev}'; os.makedirs(d,exist_ok=True); ts=','.join(f'{x*T/6:.2f}' for x in range(1,6))
        subprocess.run([PY,os.path.join(HERE,'reel.py'),pf,'--still',ts,'--kam',d,'--rychle'],check=True); print('snimky',d)
    else:
        subprocess.run([PY,os.path.join(HERE,'reel.py'),pf,'--rychle'],check=True)
        shutil.copy(f'{projekt}/katalog/_{nazev}/nahled.mp4',f'{projekt}/katalog/{nazev}.mp4'); print('hotovo',f'{projekt}/katalog/{nazev}.mp4')
