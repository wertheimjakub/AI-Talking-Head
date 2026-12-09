# Instalace na Windows
Potřeba: Python 3.12, git, ffmpeg v PATH (`winget install Gyan.FFmpeg`). Příkazy jsou pro Git Bash, spouštět v kořeni agenta.

```bash
# 1) Python prostredi (.venv v koreni agenta, gitem ignorovane)
python -m venv .venv
.venv/Scripts/python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install numpy scipy opencv-python skia-python uharfbuzz soundfile faster-whisper

# 2) maskovani postavy (RobustVideoMatting + vahy, ~100 MB)
mkdir -p ~/AI-video-tools && cd ~/AI-video-tools
git clone --depth 1 https://github.com/PeterL1n/RobustVideoMatting.git
curl -L -o RobustVideoMatting/rvm_resnet50.pth https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50.pth
```

- **Písma** Poppins a DM Serif Text (licence OFL) jsou už v `_system/fonty/`.
- **Model pro přepis** (faster-whisper `large-v3-turbo`, ~1,6 GB) se stáhne sám při prvním přepisu. Jiný model: proměnná `REEL_WHISPER` (např. `medium`).
- **Grafická karta**: torch je zde ve verzi pro CPU. Na novější NVIDIA kartě nainstalovat CUDA verzi torch (index `.../whl/cu128`). `cesty.py` ji použije sám, `REEL_CPU=1` vynutí CPU.
- **Hudba a zvuky** (`_system/hudba/`, `_system/sfx/`) nejsou v gitu kvůli licencím. Zvuky z původního systému patří do `sfx/` (key-press, click-soft, whoosh_soft1-3, whoosh_fast, click, hit_low, impact-bass-1, whoosh_pan, whoosh-short, sparkle, shutter, vše `.wav`).
- Jinde než v `~/AI-video-tools`: nastavit proměnnou `AI_VIDEO_TOOLS`.
