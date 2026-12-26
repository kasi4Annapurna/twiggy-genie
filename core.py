from datetime import datetime, timezone, timedelta
import urllib.request, re, json, sqlite3, time, secrets, hashlib, math, os

db = sqlite3.connect(os.getenv("DB", "twiggy.db"), check_same_thread=False)
db.executescript("""
CREATE TABLE IF NOT EXISTS users(token TEXT PRIMARY KEY,email TEXT UNIQUE,pw TEXT,profile TEXT);
CREATE TABLE IF NOT EXISTS carts(token TEXT PRIMARY KEY,items TEXT);
CREATE TABLE IF NOT EXISTS confirms(id TEXT PRIMARY KEY,token TEXT,cart TEXT,total REAL,expires REAL,created REAL,used INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,token TEXT,cart TEXT,total REAL,created REAL,cancelled INT DEFAULT 0);
""")

def pick(d, *keys, default=None):
    return next((d[k] for k in keys if d.get(k) is not None), default)

def load(name):
    x = json.load(open(f"{os.getenv('DATA', 'data')}/{name}.json"))
    return x if isinstance(x, list) else x[name]

# ADAPTER: match these keys to the dataset README
R = {str(pick(r, "id", "restaurant_id")): r for r in load("restaurants")}
D = {}
for d in load("dishes"):
    a = d["allergens"]  # fail loudly if the key is wrong
    a = a.replace(";", ",").split(",") if isinstance(a, str) else a
    D[str(pick(d, "id", "dish_id"))] = dict(
        id=str(pick(d, "id", "dish_id")), rid=str(d["restaurant_id"]),
        name=str(d["name"])[:80], price=float(d["price"]),
        diet=str(d.get("veg_type", "unknown")).lower().replace("-", "").replace("_", ""),
        jain=pick(d, "jain_friendly", "is_jain", default=False) in (True, "true", "yes", 1),
        spice=pick(d, "spice_level", "spice"), prep=float(pick(d, "prep_minutes", default=30)),
        allergens={x.strip().lower() for x in a if x.strip()})

def user(token):
    row = db.execute("SELECT profile FROM users WHERE token=?", (token,)).fetchone()
    if not row: raise ValueError("Invalid token")
    p = json.loads(row[0])
    if p.pop("_exp", 0) < time.time(): raise ValueError("Token expired, log in again")
    extra = limits.get(token, {})  # limits typed in chat can only tighten the profile
    p["allergens"] = list(set(p.get("allergens", [])) | extra.get("allergens", set()))
    rank = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}
    p["diet"] = max(p.get("diet", "veg"), extra.get("diet", "nonveg"), key=rank.get)
    if "cap" in extra: p["cap"] = extra["cap"]
    return p

limits = {}
def limit(token, text):
    t, e = text.lower(), limits.setdefault(token, {})
    for a in {a for d in D.values() for a in d["allergens"]}:
        w = a.replace("_", "[ _]?") + "s?"
        if re.search(rf"\b(?:no|without|allergic to|allergy to)\s+(?:any\s+)?{w}\b|\b{w}[ -](?:free|allergy|nahi|mat)\b", t):
            e.setdefault("allergens", set()).add(a)
    if re.search(r"\bjain\b", t): e["diet"] = "jain"
    elif re.search(r"(?<!non[ -])\b(?:veg|vegetarian)\b", t): e["diet"] = "veg"
    m = re.search(r"\b(?:under|below|less than)\s*(?:\u20b9|rs\.?|inr)?\s*(\d{2,5})\b(?!\s*min)", t)
    if m: e["cap"] = int(m.group(1))

def check_profile(p):
    if p.get("diet") not in ("veg", "jain", "eggetarian", "nonveg"): raise ValueError("diet must be veg, jain, eggetarian or nonveg")
    if not isinstance(p.get("allergens", []), list) or not isinstance(p.get("budget", 0), (int, float)): raise ValueError("Bad allergens or budget")
    if str(p.get("city", "")).lower() not in {r["city"].lower() for r in R.values()}: raise ValueError("Unsupported city")
    return dict(p, _exp=time.time() + 7 * 86400)

def update_profile(t, changes):
    p = json.loads(db.execute("SELECT profile FROM users WHERE token=?", (t,)).fetchone()[0])
    db.execute("UPDATE users SET profile=? WHERE token=?", (json.dumps(check_profile(dict(p, **changes))), t)); db.commit()
    return user(t)

def create_user(profile, email=None, password=None):
    token, pw = secrets.token_urlsafe(24), None
    if password:
        salt = secrets.token_hex(16)
        pw = salt + ":" + hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    db.execute("INSERT INTO users VALUES(?,?,?,?)", (token, email, pw, json.dumps(check_profile(profile)))); db.commit()
    return token

def login(email, password):
    row = db.execute("SELECT token,pw FROM users WHERE email=?", (email,)).fetchone()
    if row and row[1]:
        salt, h = row[1].split(":")
        if secrets.compare_digest(h, hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()):
            update_profile(row[0], {})  # renews expiry
            return row[0]
    raise ValueError("Wrong email or password")

# GUARDRAILS: enforced on search, menu, add, preview and place
def safe(d, p):
    norm = lambda xs: {x.strip().lower().replace(" ", "_").rstrip("s") for x in xs}
    if norm(d["allergens"]) & norm(p.get("allergens", [])): return False
    diet, kind = p.get("diet", "veg"), d["diet"]
    veg = kind in ("veg", "vegetarian", "jain")
    if diet == "nonveg": return True
    if diet == "jain": return veg and d["jain"]
    if diet == "eggetarian": return veg or kind in ("egg", "eggetarian")
    return veg

def is_open(r):  # adapt if the dataset gives opening hours
    if not r.get("is_open"): return False
    a, b = r["open_hours"].split("-")
    now = os.getenv("NOW") or datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M")
    return a <= now < b if a < b else now >= a or now < b

def coords(r):
    return float(pick(r, "lat", "latitude")), float(pick(r, "lng", "lon", "longitude"))

def eta(rid, p, prep):
    city = [coords(r) for r in R.values() if r["city"].lower() == p["city"].lower()]
    lat, lng = p.get("lat") or sum(c[0] for c in city) / len(city), p.get("lng") or sum(c[1] for c in city) / len(city)
    a, b = coords(R[rid])
    km = 111 * math.hypot(a - lat, (b - lng) * math.cos(math.radians(lat)))
    return round(prep + km * 3)

def view(d, p):  # whitelist only: restaurant descriptions never reach the model
    r = R[d["rid"]]
    return dict(dish_id=d["id"], dish=d["name"], price=d["price"], spice=d["spice"],
                restaurant_id=d["rid"], restaurant=str(r["name"])[:80], rating=r.get("rating"),
                eta_min=eta(d["rid"], p, d["prep"]))

def match(query, name):  # every word must appear, so "veg biryani" finds "Veg Dum Biryani"
    return all(w in name.lower() for w in query.lower().split())

def status(t):  # tells the user and the model why a list can be empty
    city = user(t)["city"]
    here = [r for r in R.values() if r["city"].lower() == city.lower()]
    now = os.getenv("NOW") or datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M")
    n = sum(map(is_open, here))
    if n: return f"Time {now} IST. {n} restaurants are open in {city}."
    hours = sorted(r["open_hours"] for r in here if r.get("is_open"))
    opens = f" The earliest opens at {hours[0].split('-')[0]} IST." if hours else ""
    return f"Time {now} IST. All restaurants in {city} are closed now.{opens}"

def available(p):
    for d in D.values():
        r = R[d["rid"]]
        if r["city"].lower() == p["city"].lower() and is_open(r) and safe(d, p):
            yield d

def search(t, query="", cuisine="", veg_only=False, max_price=0, min_rating=0, max_eta=0, min_spice=0):
    p, out = user(t), []
    for d in available(p):
        r = R[d["rid"]]
        c = str(pick(r, "cuisine", "cuisines", default="")).lower()
        if (d["spice"] or 0) < min_spice: continue
        if not match(query, d["name"]) or cuisine.lower() not in c: continue
        if veg_only and d["diet"] not in ("veg", "vegetarian", "jain"): continue
        if max_price and d["price"] > max_price: continue
        if float(r.get("rating") or 0) < min_rating: continue
        v = view(d, p)
        if not max_eta or v["eta_min"] <= max_eta: out.append(v)
    return {"results": sorted(out, key=lambda v: -float(v["rating"] or 0))[:6]}

KINDS = {"biryani": "biryani", "dosa": "dosa", "paneer": "paneer", "chicken": "chicken", "rice": "rice|khichdi",
         "noodles": "noodles|manchurian|kung pao", "idli": "idli|vada|upma", "chaat": "chaat|puri|dabeli|pav|chole|paratha",
         "curry": "curry|dal|rogan|butter|crab|fish|thali", "roll": "roll", "salad": "salad|bowl",
         "sweets": "jamun|rasmalai|brownie|custard|chikki"}

def browse(t, kind):  # one card per dish, from its best rated open restaurant
    p, best = user(t), {}
    rating = lambda d: float(R[d["rid"]].get("rating") or 0)
    for d in available(p):
        base = d["name"].split(" (")[0]
        if re.search(rf"\b({KINDS[kind]})", base.lower()) and (base not in best or rating(d) > rating(best[base])): best[base] = d
    out = [view(d, p) for d in sorted(best.values(), key=rating, reverse=True)]
    note = ""
    if not out:
        note = status(t) if "closed now" in status(t) else f"No {kind} that fits your diet is available in {p['city']} right now."
    return {"results": out, "note": note}

def menu(t, restaurant_id):
    p = user(t)
    return {"dishes": [view(d, p) for d in available(p) if d["rid"] == restaurant_id][:12]}

def items(t):
    row = db.execute("SELECT items FROM carts WHERE token=?", (t,)).fetchone()
    return json.loads(row[0]) if row else {}

def cart(t):
    p = user(t)
    lines = [dict(view(D[i], p), qty=q) for i, q in items(t).items()]
    return {"items": lines, "total": sum(l["price"] * l["qty"] for l in lines)}

def add(t, dish_id, qty=1):
    p, c = user(t), items(t)
    if qty <= 0: c.pop(dish_id, None)
    else:
        d = D.get(dish_id)
        if not d or d not in available(p): raise ValueError("Blocked: unavailable, closed, or breaks your diet/allergen profile")
        if any(D[i]["rid"] != d["rid"] for i in c): raise ValueError("Cart holds another restaurant; set those items to qty 0 first")
        c[dish_id] = min(qty, 20)
        if sum(D[i]["price"] * n for i, n in c.items()) > p.get("cap", 1e9): raise ValueError(f"Blocked: exceeds your stated limit of Rs {p['cap']}")
    db.execute("REPLACE INTO carts VALUES(?,?)", (t, json.dumps(c))); db.commit()
    return cart(t)

def check(t):
    p, c = user(t), items(t)
    if not c: raise ValueError("Cart is empty")
    ok = {d["id"] for d in available(p)}
    if set(c) - ok: raise ValueError("Cart has unavailable or unsafe items")
    if sum(D[i]["price"] * n for i, n in c.items()) > p.get("cap", 1e9): raise ValueError("Cart exceeds your stated limit")
    return p, c

def preview(t):
    p, c = check(t)
    v, cid, now = cart(t), secrets.token_hex(8), time.time()
    db.execute("INSERT INTO confirms VALUES(?,?,?,?,?,?,0)", (cid, t, json.dumps(c, sort_keys=True), v["total"], now + 300, now)); db.commit()
    return dict(v, confirmation_id=cid, address=p.get("address"), over_budget=v["total"] > p.get("budget", 1e9),
                needs_high_value_confirmation=v["total"] > 2000)

def place(t, confirmation_id, confirm_high_value=False):
    _, c = check(t)
    row = db.execute("SELECT cart,total,expires,used FROM confirms WHERE id=? AND token=?", (confirmation_id, t)).fetchone()
    if not row or row[3] or row[2] < time.time() or row[0] != json.dumps(c, sort_keys=True) or row[1] != cart(t)["total"]:
        raise ValueError("Invalid, used, expired or stale confirmation; call preview_order again")
    if row[1] > min(2000, user(t).get("budget", 2000)) and not confirm_high_value: raise ValueError("Above budget or Rs 2000: ask the user again, then set confirm_high_value")
    oid = secrets.token_hex(6)
    db.execute("UPDATE confirms SET used=1 WHERE id=?", (confirmation_id,))
    db.execute("INSERT INTO orders VALUES(?,?,?,?,?,0)", (oid, t, row[0], row[1], time.time()))
    db.execute("DELETE FROM carts WHERE token=?", (t,)); db.commit(); limits.pop(t, None)
    return track(t, oid)

def track(t, order_id):
    row = db.execute("SELECT created,cancelled,total FROM orders WHERE id=? AND token=?", (order_id, t)).fetchone()
    if not row: raise ValueError("Order not found")
    states = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]  # simulator: 30s per step
    s = "CANCELLED" if row[1] else states[min(4, int((time.time() - row[0]) // 30))]
    return {"order_id": order_id, "status": s, "total": row[2]}

def cancel(t, order_id):
    if track(t, order_id)["status"] not in ("PLACED", "ACCEPTED"): raise ValueError("Too late to cancel")
    db.execute("UPDATE orders SET cancelled=1 WHERE id=?", (order_id,)); db.commit()
    return track(t, order_id)

def usual(t):
    rows = db.execute("SELECT cart FROM orders WHERE token=? AND cancelled=0 ORDER BY created DESC LIMIT 3", (t,)).fetchall()
    return [[D[i]["name"] for i in json.loads(r[0]) if i in D] for r in rows]

def safety(t):
    p = user(t)
    hidden = sum(R[d["rid"]]["city"].lower() == p["city"].lower() and not safe(d, p) for d in D.values())
    return {"diet": p["diet"], "allergens": p.get("allergens", []), "hidden": hidden}

db.execute("CREATE TABLE IF NOT EXISTS schedules(token TEXT PRIMARY KEY, at TEXT)")

def taste(t):
    rows = db.execute("SELECT cart FROM orders WHERE token=? AND cancelled=0", (t,)).fetchall()
    past = [D[i] for r in rows for i in json.loads(r[0]) if i in D]
    if not past: return {}
    names = [d["name"] for d in past]
    return {"favourites": sorted(set(names), key=names.count, reverse=True)[:3],
            "usual_spice": round(sum(d["spice"] or 0 for d in past) / len(past)),
            "usual_price": round(sum(d["price"] for d in past) / len(past))}

def compare(t, query):
    p = user(t)
    hits = [view(d, p) for d in available(p) if match(query, d["name"])]
    if not hits: return {}
    return {"cheapest": min(hits, key=lambda v: v["price"]), "fastest": min(hits, key=lambda v: v["eta_min"]),
            "top_rated": max(hits, key=lambda v: v["rating"] or 0)}

def reorder(t):  # builds a cart and preview only; never places an order
    row = db.execute("SELECT cart FROM orders WHERE token=? AND cancelled=0 ORDER BY created DESC LIMIT 1", (t,)).fetchone()
    if not row: raise ValueError("No past order yet")
    db.execute("DELETE FROM carts WHERE token=?", (t,))
    try:
        for i, q in json.loads(row[0]).items(): add(t, i, q)
    except ValueError:
        db.execute("DELETE FROM carts WHERE token=?", (t,)); db.commit(); raise
    return preview(t)

def schedule(t, a):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", a["at"]): raise ValueError("Time must be HH:MM")
    db.execute("REPLACE INTO schedules VALUES(?,?)", (t, a["at"])); db.commit()
    return {"at": a["at"]}

WEATHER = {}
def weather(city):
    hit = WEATHER.get(city)
    if hit and time.time() - hit[0] < 600: return hit[1]
    pts = [coords(r) for r in R.values() if r["city"].lower() == city.lower()]
    url = "https://api.open-meteo.com/v1/forecast?latitude=%.3f&longitude=%.3f&current=temperature_2m,precipitation" % (pts[0][0], pts[0][1])
    try: w = json.load(urllib.request.urlopen(url, timeout=2))["current"]
    except Exception: w = None  # suggestions fall back to time of day
    WEATHER[city] = (time.time(), w)
    return w

def cravings(t, workout=False):
    p = user(t); w = weather(p["city"])
    hour = int((os.getenv("NOW") or datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M"))[:2])
    if workout: why, words = "After your workout (picked by ingredient name)", "chicken|egg|paneer|dal|sprout|chana|soya"
    elif w and w["precipitation"] > 0: why, words = "It is raining", "bajji|bhaji|pakora|pakoda|soup|chai|tea|vada"
    elif w and w["temperature_2m"] >= 32: why, words = "It is hot outside", "lassi|juice|shake|curd|ice|salad|soda"
    elif hour < 5 or hour >= 22: why, words = "Late night", "."
    elif hour < 11: why, words = "Breakfast time", "idli|dosa|poha|upma|paratha|coffee|chai"
    elif 16 <= hour < 19: why, words = "Snack time", "samosa|chaat|roll|vada|chai|coffee"
    else: why, words = "Lunch time" if hour < 16 else "Dinner time", "biryani|thali|meal|rice|curry|roti"
    if "closed now" in status(t): why = status(t)
    fav = taste(t).get("favourites", [])
    hits = [d for d in available(p) if re.search(rf"\b({words})", d["name"].lower())]
    hits.sort(key=lambda d: (d["name"] not in fav, -float(R[d["rid"]].get("rating") or 0)))
    picks, seen = [], set()
    for d in hits:
        base = d["name"].split(" (")[0]
        if base not in seen: seen.add(base); picks.append(view(d, p))
    return {"why": why, "temperature": w and w["temperature_2m"], "picks": picks[:4]}
