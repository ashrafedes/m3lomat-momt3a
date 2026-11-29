# Fetch Pixabay images for article categories -> tools/pixabay.json
# Usage: PIXABAY_API_KEY=xxx python tools/fetch_pixabay.py
# Merge into pexels.json: python tools/merge_photos.py
import json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get("PIXABAY_API_KEY")
if not KEY:
    sys.exit("set PIXABAY_API_KEY")

QUERIES = {
    "space": ["space galaxy stars", "planet astronomy", "nebula"],
    "science": ["science laboratory", "chemistry experiment", "physics"],
    "animals": ["wildlife animal", "animals nature", "safari animals"],
    "human": ["human anatomy", "medical health", "human body"],
    "history": ["ancient history ruins", "museum historical", "archaeology"],
    "tech": ["technology computer", "futuristic tech", "circuit board"],
    "nature": ["nature landscape", "forest nature", "natural phenomena"],
    "geo": ["earth map geography", "mountains landscape aerial", "world travel"],
    "food": ["cooking food kitchen", "egyptian food", "spices food"],
    "religion": ["quran mosque prayer", "ramadan islam", "mosque architecture"],
    "money": ["business money finance", "office work", "coins money"],
}

out = {}
for cat, queries in QUERIES.items():
    photos = []
    seen = set()
    for q in queries:
        url = ("https://pixabay.com/api/?key=%s&q=%s&image_type=photo"
               "&orientation=horizontal&per_page=15&safesearch=true"
               % (KEY, urllib.parse.quote(q)))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            data = json.load(urllib.request.urlopen(req, timeout=20))
        except Exception as e:
            print(cat, q, "FAILED:", e)
            continue
        for p in data.get("hits", []):
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            photos.append({
                "img": p["largeImageURL"],
                "thumb": p["webformatURL"],
                "credit": p["user"],
                "credit_url": p["pageURL"],
            })
    out[cat] = photos
    print(cat, len(photos))

dst = os.path.join(ROOT, "tools", "pixabay.json")
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", dst)
