#!/usr/bin/env python3
"""Search and download free stock B-roll from Pixabay and Pexels (video and photos) and Unsplash (photos).

  stock.py search "drone shot of a city at night" [--type video|photo] [--source pixabay,pexels,unsplash] [--n 6]
  stock.py get <id from search> --out-dir broll/

Keys come from PIXABAY_API_KEY, PEXELS_API_KEY and UNSPLASH_ACCESS_KEY; sources without a key are skipped.
"""
import argparse, json, os, sys, urllib.parse, urllib.request
from pathlib import Path

CACHE = Path.home() / ".contentagent" / "cache" / "stock-search.json"

# klice z _system/klice.env agenta (git ho ignoruje); promenne prostredi maji prednost
_ENV = Path(__file__).resolve().parents[3] / "_system" / "klice.env"
if _ENV.exists():
    for _l in _ENV.read_text().splitlines():
        if "=" in _l and not _l.lstrip().startswith("#"):
            _k, _v = _l.split("=", 1); os.environ.setdefault(_k.strip(), _v.strip())


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "ContentAgent-b-roll", **(headers or {})})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def best_video(files, key_w, key_link):
    files = [f for f in files if f.get(key_w)]
    hd = [f for f in files if 1280 <= f[key_w] <= 3840]
    return max(hd or files, key=lambda f: f[key_w])[key_link] if files else None


def pixabay(q, kind, n):
    k = os.environ.get("PIXABAY_API_KEY")
    if not k:
        return []
    base = "https://pixabay.com/api/videos/" if kind == "video" else "https://pixabay.com/api/"
    r = get(f"{base}?{urllib.parse.urlencode({'key': k, 'q': q[:100], 'per_page': max(3, n), 'safesearch': 'true'})}")
    out = []
    for h in r.get("hits", [])[:n]:
        if kind == "video":
            v = max(h["videos"].values(), key=lambda f: f.get("width", 0) if f.get("width", 0) <= 3840 else 0)
            out.append(dict(id=f"pixabay:{h['id']}", kind="video", url=v["url"], preview=h.get("videos", {}).get("tiny", {}).get("thumbnail"),
                            width=v.get("width"), duration=h.get("duration"), page=h["pageURL"], author=h.get("user"),
                            licence="Pixabay Content License: free commercial use, no attribution required"))
        else:
            out.append(dict(id=f"pixabay:{h['id']}", kind="photo", url=h.get("largeImageURL"), preview=h.get("previewURL"), width=h.get("imageWidth"),
                            page=h["pageURL"], author=h.get("user"), licence="Pixabay Content License: free commercial use, no attribution required"))
    return out


def pexels(q, kind, n):
    k = os.environ.get("PEXELS_API_KEY")
    if not k:
        return []
    h = {"Authorization": k}
    if kind == "video":
        r = get(f"https://api.pexels.com/videos/search?{urllib.parse.urlencode({'query': q, 'per_page': n})}", h)
        return [dict(id=f"pexels:{v['id']}", kind="video", url=best_video(v["video_files"], "width", "link"), preview=v.get("image"),
                     width=v.get("width"), duration=v.get("duration"), page=v["url"], author=v.get("user", {}).get("name"),
                     licence="Pexels License: free commercial use; credit Pexels and the creator where shown") for v in r.get("videos", [])]
    r = get(f"https://api.pexels.com/v1/search?{urllib.parse.urlencode({'query': q, 'per_page': n})}", h)
    return [dict(id=f"pexels:{p['id']}", kind="photo", url=p["src"]["original"], preview=p["src"]["medium"], width=p.get("width"),
                 page=p["url"], author=p.get("photographer"), licence="Pexels License: free commercial use; credit Pexels and the creator where shown")
            for p in r.get("photos", [])]


def unsplash(q, kind, n):
    k = os.environ.get("UNSPLASH_ACCESS_KEY")
    if not k or kind == "video":
        return []
    r = get(f"https://api.unsplash.com/search/photos?{urllib.parse.urlencode({'query': q, 'per_page': n})}", {"Authorization": f"Client-ID {k}"})
    return [dict(id=f"unsplash:{p['id']}", kind="photo", url=p["urls"]["full"], preview=p["urls"]["small"], width=p.get("width"),
                 page=p["links"]["html"], author=p["user"]["name"], download_location=p["links"]["download_location"],
                 licence="Unsplash License: free commercial use; credit the photographer on Unsplash") for p in r.get("results", [])]


SOURCES = {"pixabay": pixabay, "pexels": pexels, "unsplash": unsplash}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("--type", default="video", choices=["video", "photo"])
    s.add_argument("--source", default="pixabay,pexels,unsplash"); s.add_argument("--n", type=int, default=6)
    g = sub.add_parser("get"); g.add_argument("id"); g.add_argument("--out-dir", required=True)
    a = p.parse_args()
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    if a.cmd == "search":
        names = [x for x in a.source.split(",") if x in SOURCES]
        if not any(os.environ.get(v) for v in ("PIXABAY_API_KEY", "PEXELS_API_KEY", "UNSPLASH_ACCESS_KEY")):
            p.error("no stock API key set: add PIXABAY_API_KEY, PEXELS_API_KEY or UNSPLASH_ACCESS_KEY")
        hits = [h for name in names for h in SOURCES[name](a.query, a.type, max(1, min(a.n, 30)))]
        cache.update({h["id"]: h for h in hits})
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache))
        print(json.dumps(hits, indent=1))
        return
    h = cache.get(a.id) or p.error("unknown id: run search first")
    if h["id"].startswith("unsplash:"):
        get(h["download_location"], {"Authorization": f"Client-ID {os.environ['UNSPLASH_ACCESS_KEY']}"})  # required by Unsplash's API terms
    out = Path(a.out_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    ext = ".mp4" if h["kind"] == "video" else ".jpg"
    dest = out / (h["id"].replace(":", "-") + ext)
    if not dest.exists():
        urllib.request.urlretrieve(h["url"], dest)
    (out / "SOURCES.md").open("a").write(f"- {dest.name}: {h['author']} via {h['id'].split(':')[0].title()}, {h['page']} ({h['licence']})\n")
    print(dest)


if __name__ == "__main__":
    main()
