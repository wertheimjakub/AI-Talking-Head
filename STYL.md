# Styl (podle inspirace @_k.elsie)
Převzatý z realitního agenta, platí pro všechny talking head reels. Úpravy pro nový systém se dopíšou sem, až je uživatel určí.
## Kompozice (platí vždy)
- **Postava je vodorovně ve středu obrazu a text přesně nad ní nebo na ní.** Žádné texty do strany. Kamera hlavu sleduje sama a přiblíží jen tolik, kolik je na vystředění potřeba (zdroj 4K).
- **Tracking**: každý text i orbit visí na hlavě, hýbe se s ní a roste, když jde mluvčí blíž. Text, který se nevejde, se zmenší, nikdy neuhne.
- **Regular text má jediné místo: na hrudi těsně pod bradou** (`Y` v plan.py). Nikdy nahoru nad hlavu, oči nesmí skákat.
- **Sestava jako v referenci** (`spolu()`): malý řádek je zastrčený vlevo nahoře do velkého slova a překrývají se. Žluté slovo leží přes něj, u skla je malý navrchu. Malý začíná uprostřed, velké ho při příletu odsune. Sestava jako celek je vždy na střed.
- **Hook stojí už na prvním snímku** (`od=-1`), na vyslovené slovo přes něj přejede lesk (`lesk`) a přijde zvuk.
- Velké slovo samotné na hrudi (`hrud()`) nebo za hlavou (`nad()`, jen žlutý hook a hlavní číslo, řeč přitom běží na hrudi). Nikdy přes obličej.
- **Karty** (`karty()`) u výčtů nebo s logem či produktem z `fotky/`: za rameny, souměrně vlevo a vpravo od hlavy. Ikony: `spendlik` (místo), `graf` (růst, výsledek), `pudorys` (plán, rozvržení).
## Střih
- **Pauzy a nádechy vždy pryč** (`bez_pauz()`): vše o víc než 19 dB tišší než řeč a delší než 0,14 s se vystřihne, před slovem zůstane 0,05 s a za ním 0,07 s. Na každém řezu kamera skočí na jiný zoom.
## Motion grafika (podle inspirace: finanční a hypoteční reels)
- **Celoobrazové karty** (`karta_plna(od, do, [txt(...)], pozadi, symbol)`): na čísla a pointy vystřídají mluvčího na 1-4 s. Pozadí vínová `#6e0f1f`, krémová `#f3eedb` (text vínový) nebo tmavě modrá `#16223a`, klidně přechod `[nahoře, dole]`. Typografie ve vrstvách: malý popisek verzálkami s prostrkáním (`proklad=.16`), velké číslo nebo slovo (Inter Black), pod ním krátký řádek. Velký průsvitný symbol v pozadí (`symbol=dict(text='%', kryti=.09)`). Položky naskakují, jak je mluvčí říká (`txt(..., od=t('slovo'))`).
- **Odpočet** na kartě (`txt('30 let', pocitat=[0,30], sablona='{} let')`) je součást tohoto stylu.
- **B-roll** (`broll('broll/soubor.mp4', od, do, texty=[...], cb=True, ken=(1,1.1), ztmavit=.35)`): přes celou obrazovku, pomalé najetí, volitelně černobíle a s číslem navrch. Záběry ve složce projektu `broll/`, zdroj a licence v `broll/SOURCES.md`.
- **Odznak** (`odznak('5 %', od, do, pod='PRAVIDLO')`): rámeček na hrudi pro pojem nebo pravidlo.
- **Efekty**: `otres(čas)` na dopad pointy, `blesk(čas)` bílý záblesk na střih, karty mají zrno a vinětu (`efekty={'zrno','vinetace'}`). RGB rozklad (`'aberace'`) jen na výslovné přání, uživatel ho nemá rád.
- **Katalog**: všechny pojmenované grafiky, přechody a efekty jsou v [KATALOG.md](KATALOG.md). Uživatel říká názvy (`/jmenovka`, `/text-za-hlavou`, …), každý odpovídá jedné funkci ve `styl.py`.
- **Trojice** (`trojice(nad, t1, velké, t2, pod, t3, do, vel)`): velké slovo na hrudi a malé řádky nad ním a pod ním.
- Písmo `styl.PISMO='inter'` a `styl.KURZIVA=False` = čistý bílý styl jako v inspiraci.
- Bez masky (`uloz(maska=False)`, pomalé PC): hlava se hledá podle obličeje, texty za hlavou nejsou schované za postavou, proto hook dát nad vlasy (`vys=.65`).
## Text
- **Poppins**: Bold na klíčová slova, Regular na řeč a úvody (76-92 px). Skutečný kerning, vystředění podle kresby písmen.
- Dvě barvy na video: **zlatožlutá** na fakta a pointy, **tyrkysové sklo** na důležitá slova. Sklo musí být opravdu průhledné, proto patří před postavu (přes oblek a ruce), ne na holou zeď. Růžová a `sklo_teple` jen na přání.
- **Nesmí to být moc vyleštěné.** Plochá výplň, vodorovný přechod s jedním horkým místem, písmena natěsno (-7 %) a u žluté každé vrhá stín na předchozí. Po příletu přes velké slovo jednou přejede lesk. Žádné fazety ani obrysy.
- Regular text je kurzívou (`KURZIVA` v plan.py) a má za sebou lehký měkký stín.
- Běžná řeč: jedno až dvě slova na hrudi. Text začíná na vyslovené slovo.
## Pohyb
- Velká slova přiletí z boku (0,42 s, dráha 950 px, hrubé rozmazání) a odletí stejně. Strany střídat. Číslo zoomem. Titulky krátký posun. Nabíhání po písmenech (`znaky`) nepoužívat.
- **Blikání** po celých snímcích: `ven: blik` = 2× zhasne a zmizí, `blikne: čas` = 3× zhasne a zůstane. Nejvýš jednou na větu.
- **Orbit**: 6-8 fotek z `fotky/` (produkty, ukázky práce) kolem pasu, 2,5-3,5 s. **Jen když si o něj uživatel řekne.**
- `kamera` jsou násobky základního přiblížení: hook 1,1 → 1, důležité slovo 1,1-1,45. Mezi záběry švih.
## Luxe Title Pack (VBF, koupený, převedený do enginu)
- `dovnitr/ven: tracking` = písmena se sjedou z rozestupu a zaostří, při odchodu se stáhnou (velká slova). `luxe` = vyjede 76 px zdola s rozmazáním (malé řádky, titulky). `flicker` = náhodně problikne po snímcích, zní samo.
- `follower` = písmena naskočí v náhodném pořadí (výčty). `psani` = Luxe Write, text se vypíše zleva po znacích (jména, názvy, citace, nejlépe se serifem).
- Všechny texty mají stín z balíčku: tmavý měkký závoj kolem písma bez posunu.
- `pismo='serif'` = DM Serif Text (kurzíva pro hook). `zare=1` = jemná záře v barvě textu. Lesk je úzký šikmý pruh pod úhlem -34°.
- `pocitat=[od, do]`, `sablona='{} věci'`, `delka` = číslo doběhne. **Jen když si o to uživatel u konkrétního čísla řekne.**
- Časy jsou kratší než v Resolve (0,55 s příchod, 0,32 s odchod), krátká slova by se jinak nestihla usadit.
## Zvuk (stavba podle reference, `_system/zvuk.py`)
- Každý recept skládá víc vrstev a pokaždé zní trochu jinak: `slovo` klik titulku, `vzduch` malý řádek, `nastup` skleněné slovo, `duraz` žluté slovo (svist, sub, úder, zvonivý tón), `dopad` hlavní číslo nebo nový záběr, `svih`, `riser` (čas = konec), `zare`, `foto`. Blikání zní samo.
- Hudba hraje s obrazem (`hudba.prubeh`: čas, dB, otevření 0-1): začíná tlumeně, před pointou vypadne, s dopadem naskočí. `uloz(hudba='soubor.wav', nastup=čas)`: `nastup` je čas ve skladbě, kde naskočí, a padne na střih. Výchozí `hudba='auto'` vezme první skladbu v `_system/hudba`. Basy ladí do G, u jiné skladby změnit `G` v `zvuk.py`.
- Celek -14 LUFS, řeč musí být vždy srozumitelná.
## Prvky plánu
`od/do` s ve výsledném videu; `y` px od temene (vzadu) nebo od brady (vpředu); `vel` px na obrazovce; `vrstva` vzadu/vpredu; `barva` bila/zluta/sklo/ruzova/sklo_teple; `vaha` bold/regular; `kurziva`; `dovnitr` znaky/zleva/zprava/zdola/shora/zoom/prolnuti/strih; `ven` prolnuti/zprava/zleva/strih/blik; `blikne`; `skupina` drží texty pohromadě; `zvuk`, `zvuk_db`, `pan`; `typ: karta` s `ikona` spendlik/pudorys/graf nebo `obrazek` (logo, produkt); `typ: orbit` s `fotky`, `vel`, `pomer`, `polomer`, `otacky`.
`svihy: [čas]` v plánu = švih uvnitř záběru, schová rozmazané nebo trhnuté místo, text přitom stojí.
Kontrola trackingu: `reel.py plan.json --kontrola`.
