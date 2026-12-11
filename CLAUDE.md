# Agent: střih talking head reels
Svislá videa 9:16, kde jeden člověk mluví do kamery. Videa jsou pro klienty z různých oborů. Uživatel mluví česky a barvy ladí v DaVinci Resolve. Pravidla stylu: [STYL.md](STYL.md). Pojmenované grafiky a přechody (uživatel říká „dej /název sem“): [KATALOG.md](KATALOG.md).
Systém vznikl z realitního agenta (původní repo se **nemění**). Repozitář: https://github.com/wertheimjakub/AI-Talking-Head (origin; původní zdroj = upstream). Do gitu jde jen engine, efekty a skilly, nikdy data klientů (`klienti/` kromě `_VZOR`, footage, náhledy, klíče).

## Postup
Složka projektu je v kořeni agenta a obsahuje `raw footage/`, volitelně `fotky/` (logo, produkt, ukázky) a `zadani.txt` (vzor v [_system/zadani_vzor.txt](_system/zadani_vzor.txt): kdo mluví, obor, klient, fakta, jazyk). Vše dělá skill `/reel <složka>` (.claude/skills/reel/SKILL.md). Starší verze enginu jsou v `_system/zaloha/`.
**Stránka ke schválení textů před renderem: ZAPNUTO** (`_system/navrh.py`; vypnout, až to uživatel řekne).
Příkaz: `/reel <složka> [poznámky]`, po uložení stránky „hotovo“.

## Klienti
Každý klient má složku `klienti/<Klient>/` s `klient.txt` (stálé nastavení) a volitelně `moje_styly.json` (vlastní styly textů). Videa jsou v podsložkách: `/reel klienti/<Klient>/<video>`. Nový klient = kopie `klienti/_VZOR/`.

## Prostředí (Mac, původně Windows)
- Python s knihovnami je v `.venv` v kořeni agenta (`.venv/bin/python`, na Windows `.venv\Scripts\python.exe`), instalace: [_system/instalace.md](_system/instalace.md). Cesty jsou v `_system/cesty.py`.
- Maskování postavy: RobustVideoMatting v `~/AI-video-tools/RobustVideoMatting` (jinde: proměnná `AI_VIDEO_TOOLS`). Přepis: faster-whisper (`_system/prepis.py`).
- Písma Poppins, Inter a DM Serif Text (OFL) jsou v `_system/fonty/`, model detekce obličeje (YuNet, MIT) v `_system/modely/`.
- Hudba (`_system/hudba/`) a zvuky (`_system/sfx/`) nejsou v gitu. Když chybí, video je bez hudby a chybějící vrstvy zvuků se vynechají.

## Pravidla
- RGB rozklad jen na výslovné přání.
- Orbit jen na výslovné přání. Odpočet čísel (Count) jen na celoobrazových kartách (styl inspirace) nebo na přání.
- Barvy záběrů neměnit, zdroj je log.
- Originály nikdy nepřepisovat.
- Fakta (čísla, ceny, jména, názvy firem, adresy) jen z řeči nebo `zadani.txt`, nikdy nevymýšlet.
- Výstup: jen `vystup/nahled.mp4` v plné kvalitě (DaVinci/Resolve se nedělá, jen na výslovné přání). Render co nejrychlejší a s co nejméně kroky: jedna kontrola snímků, jeden render.
- Hudba v `_system/hudba` je jen pracovní, před publikací ověřit licenci.
