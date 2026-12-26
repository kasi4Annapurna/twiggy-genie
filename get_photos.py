"""Run once: python get_photos.py  (saves img/<dish>.jpg and img/CREDITS.md)"""
import json, re, os, time, urllib.request as u, urllib.parse as q
os.chdir(os.path.dirname(os.path.abspath(__file__)))
H = {"User-Agent": "TwiggyGenieStudentProject/1.0"}
def get(url):
    for wait in (30, 60, 120, None):
        try: return u.urlopen(u.Request(url, headers=H), timeout=20).read()
        except Exception as e:
            if wait is None or getattr(e, "code", 429) != 429: raise
            print("  waiting", wait, "seconds, then retrying", flush=True); time.sleep(wait)
names = sorted({d["name"].split(" (")[0] for d in json.load(open("data/dishes.json", encoding="utf-8"))})
print(len(names), "dishes")
for n in names:
    slug = re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
    path = f"img/{slug}.jpg"
    if os.path.exists(path): continue
    words = n.split()
    for term in [n, " ".join(words[-2:]), words[-1]]:  # full name first, then simpler
        try:
            url = "https://commons.wikimedia.org/w/api.php?" + q.urlencode(dict(action="query", format="json", generator="search", gsrnamespace=6, gsrlimit=5, gsrsearch=f"{term} food filetype:bitmap", prop="imageinfo", iiprop="url|mime|extmetadata", iiurlwidth=500))
            pages = sorted(json.loads(get(url)).get("query", {}).get("pages", {}).values(), key=lambda p: p["index"])
            info = next((p["imageinfo"][0] for p in pages if p["imageinfo"][0]["mime"] == "image/jpeg"), None)
            if not info: continue
            data = get(info["thumburl"])
            open(path, "wb").write(data)
            meta = info.get("extmetadata", {})
            author = re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "unknown")).strip()
            open("img/CREDITS.md", "a", encoding="utf-8").write(f"- {slug}: {author}, {meta.get('LicenseShortName', {}).get('value', '?')}, {info['descriptionurl']}\n")
            print("ok", n); break
        except Exception as e:
            print("skip", n, e); break
    time.sleep(5)