"""Cesty a prostredi na jednom miste (Windows i Mac). Import: from cesty import *"""
import os,sys,glob
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE)
NASTROJE=os.environ.get('AI_VIDEO_TOOLS') or os.path.expanduser('~/AI-video-tools')  # RobustVideoMatting a modely mimo repo
RVM=os.path.join(NASTROJE,'RobustVideoMatting'); RVM_VAHY=os.path.join(RVM,'rvm_resnet50.pth')
def venv_python(d):
    for p in(os.path.join(d,'.venv','Scripts','python.exe'),os.path.join(d,'.venv','bin','python')):
        if os.path.exists(p): return p
    return sys.executable
PY=venv_python(ROOT)  # python s torch, skia, faster-whisper (.venv v koreni agenta)
FONTY=[os.path.join(HERE,'fonty'),os.path.expanduser('~/Library/Fonts'),os.path.join(os.environ.get('LOCALAPPDATA',''),'Microsoft','Windows','Fonts'),r'C:\Windows\Fonts']
def font_soubor(jmeno):
    """cesta k Poppins-Bold.ttf apod.; nejdriv _system/fonty"""
    for d in FONTY:
        p=os.path.join(d,jmeno+'.ttf')
        if os.path.exists(p): return p
    raise SystemExit(f'chybi pismo {jmeno}.ttf (patri do {FONTY[0]})')
def fonty_seznam(): return sorted({os.path.basename(f)[:-4] for d in FONTY for f in glob.glob(os.path.join(d,'Poppins-*.ttf'))+glob.glob(os.path.join(d,'Inter-*.ttf'))+glob.glob(os.path.join(d,'DMSerifText-*.ttf'))+glob.glob(os.path.join(d,'Quicksand-*.ttf'))})
def utf8():
    """vypisy s diakritikou i v konzoli Windows"""
    for s in(sys.stdout,sys.stderr):
        try: s.reconfigure(encoding='utf-8')
        except Exception: pass
def zarizeni(torch):
    """mps (Mac), cuda (jen kdyz na karte opravdu jede), jinak cpu"""
    if os.environ.get('REEL_CPU'): return 'cpu'
    if torch.backends.mps.is_available(): return 'mps'
    if torch.cuda.is_available():
        try: (torch.ones(8,device='cuda')*2).sum().item(); return 'cuda'
        except Exception: pass
    return 'cpu'
def moje_styly(slozka=None):
    """moje_styly.json klienta: hleda od slozky videa nahoru (klienti/<Klient>/moje_styly.json), jinak spolecny v _system"""
    d=os.path.abspath(slozka or os.getcwd())
    while d.startswith(ROOT+os.sep):
        p=os.path.join(d,'moje_styly.json')
        if os.path.exists(p): return p
        d=os.path.dirname(d)
    return os.path.join(HERE,'moje_styly.json')
