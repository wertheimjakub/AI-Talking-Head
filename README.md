# AI Talking Head Reels

Agent pro [Claude Code](https://claude.com/claude-code), který z natočeného videa, kde člověk mluví do kamery, udělá hotový svislý reel 9:16: střih, titulky, motion grafiku, b-roll a zvuk.

## Co s tím můžeš dělat
- **Hotový reel jedním příkazem:** dáš složku s videem a v Claude Code napíšeš `/reel <složka>`. Agent video přepíše, navrhne texty ke schválení a vyrenderuje náhled.
- **Motion grafika a efekty:** titulky, celoobrazové karty, checklist, graf, text za hlavou, skleněný text, telefon s chatem, okno aplikace, rámeček s výlomem hlavy, oddálení do okna, výměna pozadí, vertigo a další. **Seznam všech efektů a jak je zavolat najdeš v [KATALOG.md](KATALOG.md).**
- **Vlastní styly pro klienty:** zkopíruj `klienti/_VZOR` jako `klienti/<Jméno>` a vyplň `klient.txt` (barvy, písmo, tón, CTA). Všechna videa toho klienta pak budou vypadat stejně. Videa dávej do `klienti/<Jméno>/<video>/raw footage/` a spusť `/reel klienti/<Jméno>/<video>`.
- **Pravidla stylu** (kompozice, střih, typografie): [STYL.md](STYL.md).

## Instalace
Potřebuješ Claude Code, Python 3.12, git a ffmpeg.

**Mac:**
```bash
brew install python@3.12 ffmpeg
python3.12 -m venv .venv
.venv/bin/python -m pip install torch torchvision numpy scipy opencv-python skia-python uharfbuzz soundfile faster-whisper fonttools
mkdir -p ~/AI-video-tools && cd ~/AI-video-tools
git clone --depth 1 https://github.com/PeterL1n/RobustVideoMatting.git
curl -L -o RobustVideoMatting/rvm_resnet50.pth https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50.pth
```

**Windows:** postup je v [_system/instalace.md](_system/instalace.md).

Pak otevři složku v Claude Code a napiš `/reel <složka s videem>`.

## Co v repozitáři není
- **Hudba a zvukové efekty**: kvůli licencím. Vlastní `.wav` dej do `_system/hudba/` a `_system/sfx/` (názvy v [_system/instalace.md](_system/instalace.md)). Bez nich bude video bez hudby a zvuků, jinak vše funguje.
- **B-roll z Pixabay**: potřebuje vlastní API klíč (zdarma na pixabay.com/api/docs). Ulož ho do `_system/klice.env` jako `PIXABAY_API_KEY=...`.

## Výstup a rychlost
`vystup/nahled.mp4`: hotové video pro Instagram v plné kvalitě (−14 LUFS). Nic dalšího není potřeba, DaVinci Resolve se nepoužívá.

Výchozí nastavení je na co nejrychlejší render bez ztráty kvality:
- render běží paralelně ve 4 částech (počet: proměnná `REEL_VLAKNA`)
- záběr se čte v původní velikosti, nic se zbytečně nezvětšuje
- maska postavy se počítá jen tam, kde je grafika za postavou
- agent dělá jednu kontrolu snímků a jeden render, takže šetří čas i kredity v Claude Code

Minuta videa se na Macu M-series vyrenderuje zhruba za 3–6 minut.

Písma Poppins, Inter, Quicksand, Playfair Display a DM Serif Text jsou pod licencí OFL a jsou přiložená.
