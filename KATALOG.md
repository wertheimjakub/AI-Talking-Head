# Katalog motion grafiky

Každá položka má název. Stačí napsat třeba „na ‚30 let‘ dej /text-za-hlavou“ nebo „/jmenovka na začátek: Petr Novák, hypoteční specialista“.
Ukázky na 5s kusu testovacího klipu: `test/katalog/<název>.mp4`.
Vytvoří je `python _system/katalog.py test <název|vse>`. S `--still` místo videa vzniknou jen kontrolní snímky.
V plánu (`plan.py`) má každá položka vlastní funkci ze `styl.py`.
Časy se zadávají přes `t('slovo')`. Pozice `x,y` se počítají od brady mluvčího, pokud u položky není uvedeno jinak.

## Grafika

| Název | Co to je | V plánu |
|---|---|---|
| /karty-za-rameny | Tmavé skleněné kartičky vedle hlavy. Obsahují popisek, velké číslo s odpočtem, malý text a zelený štítek. Naskočí s překmitem a jemně se vznášejí. | `karty_za_rameny(od, do, vlevo=dict(popis, cislo nebo pocitat+sablona, pod, stitek), vpravo=...)` |
| /sklo-graf | Panel z mléčného skla s rozmazaným záběrem pod sebou. Vlevo nahoře je popisek, vpravo velké číslo s odpočtem a pod nimi rostoucí sloupce s popisky. | `sklo_graf(od, do, 'Popisek', pocitat=[0,30], sablona='{} let', sloupce=[('rok 1',.15), ...])` |
| /samolepka | Zamrzlý snímek, na kterém je postava vystřižená jako samolepka s bílým obrysem. Pozadí ztmavne a vše začne zábleskem. | `samolepka(od, do)` |
| /jmenovka | Oranžová šikmá cedulka se jménem a pod ní tmavý štítek s rolí. | `jmenovka('Jméno', od, do, role='role')` |
| /text-za-hlavou | Obrovské úzké písmo (Anton) za hlavou: hlava ho překrývá. | `text_za_hlavou('30 LET', od, do)` |
| /neon-ikona | Svítící žlutá čárová ikona, která se nakreslí a problikne. Ikony: domek, klic, graf, procenta, kalendar, telefon, mince, dokument, cepice, kosik. | `neon_ikona('domek', od, do)` |
| /3d-ikona | Barevná ikona (emoji 🏠 💰 📈 🔑 📄 💳 …), která naskočí, kývá se a vznáší. | `ikona_3d('🏠', od, do)` |
| /kombo | Tři vrstvy písma přes sebe: tenký malý řádek, velké tučné slovo kurzívou a psané písmo. | `kombo('malý', t1, 'Velké', t2, 'psané', t3, do)` |
| /fokus | Rohové závorky kolem obličeje, rozmazané pozadí a volitelně slovo pod tím. | `fokus(od, do, text='slovo')` |
| /foto-v-ruce | Plovoucí fotka se zaoblenými rohy a popiskem. Fotky se berou ze složky `fotky/`. | `foto_v_ruce('fotky/x.jpg', od, do, popis='600K')` |
| /penize | Výbuch bankovek (nebo jiného emoji), které odletují a padají přes obraz. | `penize(cas)`, případně `penize(cas, znak='🪙')` |
| /karta-plna | Karta přes celou obrazovku s typografií a odpočtem čísla. | `karta_plna(od, do, [txt(...)], pozadi=...)` |
| /broll | Stock záběr přes celou obrazovku, volitelně černobílý a s textem. | `broll('broll/x.mp4', od, do)` |
| /odznak | Velký text v rámečku na hrudi a pod ním malý popisek. | `odznak('text', od, do, pod='POPISEK')` |
| /trojice | Velké slovo na hrudi a malé řádky nad ním a pod ním. | `trojice(...)` |
| /hook | Velký text za hlavou hned na prvním snímku. | `hook(...)` |
| /titulky | Běžná řeč po 1–2 slovech. | `titulky(...)` |
| /checklist | Tmavý panel z matného skla nahoře nad hlavou. Má nadpis verzálkami, počítadlo „1 z 4“ a žlutý pruh postupu. Položky se vypíšou, když je mluvčí řekne, a pak se odškrtnou žlutou fajfkou. | `checklist(od, do, 'Nadpis', [('Položka', t('slovo')), ...])` |
| /graf-cara | Svítící čára grafu roste zleva doprava ZA HLAVOU. Je pod ní mřížka s popisky dnů, štítek „RŮST ↗“ s čárkovanou čarou a pulzující bod. Pozadí za postavou se ztmaví. | `graf_cara(od, do, hodnoty=[...0-1], popisky=[...], stitek='RŮST')` |
| /obalka | Obří patkový nadpis jako na obálce časopisu (Playfair Display) ZA HLAVOU. Písmena vyjedou zespodu a kolem obrazu se nakreslí tenký rámeček. | `obalka('MILIONY', od, do)` |
| /jmenovka (čistá) | Decentní tmavá karta vlevo nahoře se jménem a rolí (nepleta se s titulky). | `jmenovka('Jméno', od, do, role='role', styl='cista', barva='#hex')` |
| /zed | Za postavou se po jedné objeví karty (Headline Wall / Couch Wall): papírové výstřižky titulků (`styl='papir'`) nebo tmavé příspěvky se zhlédnutími (`styl='post'`), případně fotky. Pozadí se lehce ztmaví. | `zed(od, do, ['Titulek', ('Text','1,2M'), 'fotky/x.jpg'], styl='papir')` |
| /ui-okno | Světlé okno aplikace v horní části ZA postavou (UI World): název, řada náhledů (fotky nebo šedé), štítek se zvýrazňovačem a pole, do kterého se píše text. | `ui_okno(od, do, nadpis='Pozemek', psani='Ověř sítě', stitek='SÍTĚ', obrazky=[...])` |
| /telefon | Telefon vedle hlavy (Phone Mockup), v něm chat; zprávy naskakují v daných časech, na konci tlačítko. | `telefon(od, do, [('Otázka', t('slovo'), 'ja'), ('Odpověď', cas, 'on')], aplikace='Makléř', tlacitko='Domluvit')` |
| /cmaranice | Ručně kreslená ikona u hlavy, která se chvěje (Doodle Boil), a bílý čmáraný obrys kolem postavy. Tvary: srdce, hvezda, sipka, blesk, smajlik, otaznik, vykricnik, korunka, zarovka, domek, graf, klapka, podtrzeni. | `cmaranice('domek', od, do, vypln='#9B72FF')` (`obrys=False` = bez obrysu) |
| /sklo-text | Obří text ze skla ZA hlavou (Glass Type): přes písmena je vidět rozmazaný záběr, mají světlé hrany a lesk. | `sklo_text('SÍTĚ', od, do)` |
| /vylom | Záběr se zmenší do rámečku telefonu na tmavém pozadí a hlava z něj vylomí nahoru (Frame Break); uvnitř ikony reelu. | `vylom(od, do, jmeno='@ucet')` (`ig=False` = bez ikon) |
| /oddaleni | Celý záběr odjede do okna aplikace na světlém pozadí (Pullback Reveal); v bočním panelu se odškrtávají kroky, dole se plní pruh renderu. | `oddaleni(od, do, kroky=[('Přepis', cas), ...])` |
| /pozadi | Místo pozadí barevný přechod nebo obrázek, postava zůstane (Green Screen). Hodí se s /ui-okno nebo /telefon za postavou. | `pozadi(od, do, barvy=('#5B2EE0','#14093F'))` nebo `obrazek='fotky/x.jpg'` |
| /vertigo | Dolly zoom: pozadí se vzdaluje (zoom<0) nebo blíží, postava stojí. Na 1–2 s pod důležitou větou. | `vertigo(od, do, zoom=-.15)` |

## Přechody

| Název | Co to je | V plánu |
|---|---|---|
| /rozostreni | Celý obraz se rozmaže a zase zaostří. Nejlíp funguje na střihu. | `rozostreni(cas)` |
| /vir | Otočení se zoomem přes střih. | `vir(cas)` |
| /zablesk | Bílý záblesk přes obraz. | `zablesk(cas)` |
| /svih | Rychlý švih s rozmazáním na střihu. | `strih([..., ('klip', od, do, 'svih')])` |

## Efekty

| Název | Co to je | V plánu |
|---|---|---|
| /otres | Krátké zatřesení obrazem při dopadu. | `otres(cas, sila=16)` |
| /zrno | Filmové zrno na celoobrazových kartách a B-rollu. | `efekty={'zrno':.06}` |
| /vineta | Ztmavení okrajů. | `efekty={'vinetace':.3}` |
| /rgb | Rozklad barev. Ve výchozím stavu je vypnutý a použije se jen na přání. | `efekty={'aberace':1}` |

Náhledy efektů (jen lokálně, nejsou v gitu) z inspirace `inspirace/efekty_17/`: `katalog_nahledy/checklist_graf_obalka.jpg`, `katalog_nahledy/efekty17_a.jpg` (/zed, /ui-okno, /telefon, /cmaranice) a `katalog_nahledy/efekty17_b.jpg` (/sklo-text, /vylom, /oddaleni, /pozadi, /vertigo). Paper Cut se nedělá. Orbit, Digital Zoom a Zoom Through Cut už engine umí (orbit, kamera, /vir).

## Maska postavy
Na tomhle PC se celé video nemaskuje, protože by to bylo moc pomalé.
Maska se spočítá jen pro úseky, kde ji položka potřebuje: /text-za-hlavou, /fokus, /samolepka, /graf-cara, /obalka a všechny nové efekty kromě /oddaleni bez postavy. Na 2–3 s úseku to trvá zhruba 2–4 min.
