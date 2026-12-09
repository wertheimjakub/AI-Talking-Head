---
name: reel
description: Z natočeného talking head materiálu (člověk mluví do kamery, libovolný obor) udělá hotový svislý reel 9:16 (střih, grafika z Luxe packu, zvuk, náhled a soubory do Resolve), se stránkou ke schválení textů. Použij, když uživatel napíše /reel, dá složku s raw footage nebo řekne „udělej reel“.
---
`/reel <složka> [poznámky]`. Složka je v kořeni agenta a obsahuje `raw footage/`, volitelně `fotky/` a `zadani.txt` (vzor `_system/zadani_vzor.txt`). Bez argumentu vezmi nejnovější složku bez `vystup/`. Poznámky („dobrý je druhý pokus“, „logo u představení“, „odpočet u čísla 30“) mají přednost. Platí [STYL.md](../../../STYL.md) a CLAUDE.md.
Běží na Windows. Příkazy pouštěj přes Bash: `A` = kořen agenta, `PY="$A/.venv/Scripts/python.exe"`. Všechny skripty spouštěj s `$PY`, nikdy s `python3`. Když `.venv` chybí, postupuj podle `_system/instalace.md`.

**Když složka už má `plan.py` a `upravy.json`** (uživatel napsal „hotovo“ nebo znovu `/reel`): přeskoč na krok 6.

1. **Zadání a přepis**: přečti `zadani.txt`. Pokud chybí, zjisti z řeči, kdo mluví a o čem, a nejasnosti napiš uživateli. Pak `$PY $A/_system/priprav.py "<složka>" [jazyk]` (výchozí `cs`). Slova s `?`, jména, názvy firem a odborné výrazy ověř podle zadání.
2. **Střih**: **pauzy a nádechy vždy pryč**: každý úsek klipu skládej přes `bez_pauz(klip, od, do)` (v `styl.py`, řeže podle hlasitosti, ne podle přepisu). Ručně jen přeřeky a opakované pokusy (z nich poslední dobrý). Kdyby řez usekl slovo, zvětši `pred`/`po` nebo `min_pauza`. `svih` jen při změně místa nebo tématu.
3. **Plán**: `plan.py` ve složce podle `$A/_system/vzor_plan.py` (funkce a šablony Luxe v `styl.py`). Vyber:
   - `hook()`: 1-2 slova za hlavou už na prvním snímku (Shine). Hook je slib nebo problém, kvůli kterému divák zůstane.
   - na větu nejvýš jedno velké slovo; žlutá = čísla a fakta, sklo = důležitá slova, bílá + `write` = jména, názvy, citace; výčty `follower`, konec věty `flicker`, ostatní `tracking`; zbytek řeči `titulky`
   - `karty` jen tam, kde pomůžou (výčet, logo klienta, produkt). Obrázek z `fotky/` má přednost před ikonou.
   - výzva na konci (CTA ze zadání) jako poslední velké slovo nebo celoobrazová karta
   - **motion grafika** (STYL.md): 3-5 celoobrazových karet na čísla a pointy (`karta_plna`, odpočet čísla na kartě patří ke stylu), `odznak` na pojem, `otres` a `blesk` na pointu, `trojice` místo samotného velkého slova, B-roll (`broll`) tam, kde mluví o věci, kterou jde ukázat. Mluvčí ale musí být na obrazovce aspoň polovinu času.
   - **katalog** ([KATALOG.md](../../../KATALOG.md)): když uživatel řekne název (`/jmenovka`, `/text-za-hlavou`, `/samolepka`, `/vir` …), použij odpovídající funkci ze `styl.py`. Bez přání vyber 2–4 položky, které sedí k obsahu. RGB rozklad jen na přání.
   - **odpočet čísel (`pocitat`) jen u čísla, které uživatel určí. Orbit jen na vyžádání.**
   - čísla, ceny, jména a názvy jen z řeči nebo `zadani.txt`
4. **Kontrola**: `cd "<složka>" && $PY plan.py && $PY $A/_system/reel.py plan.json --kontrola`. Rychlá místa prohlédni a rozmazaná schovej přes `uloz(svihy=[čas])`. Karty a odznaky prohlédni na snímcích: `$PY $A/_system/reel.py plan.json --still 1.2,5.3 --kam .cache/snimky` (stránka ke schválení je v živém náhledu nekreslí). Samotný střih rychle: `$PY $A/_system/strih_nahled.py plan.json`.
5. **Stránka ke schválení** (dokud ji uživatel nevypne, stav je v CLAUDE.md): `$PY $A/_system/navrh.py "<složka>"` spusť **na pozadí**. Vyrenderuje náhledy, otevře stránku v prohlížeči a po „Uložit“ zapíše `upravy.json` a skončí, takže se o uložení dozvíš sám. Uživateli napiš 3-5 řádků: co z videa vypadlo, nejistá místa a že má stránku otevřenou. Pak čekej. Řekne-li „rovnou“, krok přeskoč.
6. **Render**: `$PY plan.py` (načte `upravy.json`) a `$PY $A/_system/reel.py plan.json` na pozadí (`--rychle` = koncept bez plného rozmazání pohybu, na slabém PC). Na slabém PC bez grafické karty `uloz(maska=False)`. Bez grafické karty trvá maskování postavy dlouho (při prvním renderu několik minut na 10 s videa), maska se pak drží v `.cache`. Prohlédni všechny `.cache/prehled_*.jpg`: překryvy, obličej, střed, diakritika. Chyby oprav a vyrenderuj znovu.
7. **Předání**: `explorer.exe /select,"<složka ve Windows tvaru>\vystup\nahled.mp4"` a pár řádků, co je hotové. Další připomínky zapracuj do `plan.py` nebo `upravy.json` a opakuj krok 6.

Trvalou připomínku ke stylu hned zapiš do STYL.md (u šablon a výchozích hodnot i do `styl.py`).
