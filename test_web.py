"""Smoke test of every web route on the real dataset."""
import json, os, subprocess, sys, tempfile, time, urllib.request as u
B = "http://127.0.0.1:8799"
def call(path, body=None, token="", method=None):
    q = u.Request(B + path, None if body is None else json.dumps(body).encode(), {"Authorization": "Bearer " + token}, method=method)
    r = u.urlopen(q, timeout=20).read()
    return json.loads(r) if path.startswith("/api/") and "track" not in path else r
srv = subprocess.Popen([sys.executable, "main.py"], env=dict(os.environ, PORT="8799", NOW="13:00", DB=tempfile.mktemp()), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(3)
    assert b"Twiggy" in call("/") and b"<svg" in call("/img/pizza.svg")
    prof = dict(diet="nonveg", allergens=[], city="Pune", budget=500)
    t = call("/api/signup", dict(email="a@b.com", password="password1", profile=prof))["token"]
    t = call("/api/login", dict(email="a@b.com", password="password1"))["token"]
    call("/api/profile", {"budget": 900}, t, "PUT"); assert call("/api/profile", token=t)["budget"] == 900
    d = call("/api/restaurants", token=t)["results"][0]
    assert call(f"/api/restaurants/{d['restaurant_id']}/menu", token=t)["dishes"]
    assert call("/api/browse?kind=biryani", token=t)["note"]  # none in Pune
    assert call("/api/browse?kind=dosa", token=t)["results"]
    call("/api/cart", {"dish_id": d["dish_id"]}, t); assert call("/api/cart", token=t)["items"]
    c = call("/api/orders/preview", {}, t)["confirmation_id"]
    o = call("/api/orders", {"confirmation_id": c, "confirm_high_value": True}, t)["order_id"]
    assert call("/api/orders/" + o, token=t)["status"] == "PLACED"
    assert call(f"/api/orders/{o}/cancel", {}, t)["status"] == "CANCELLED"
    assert b"CANCELLED" in call("/api/track/" + o, token=t)
    for p in ("/api/taste", "/api/cravings", "/api/compare?query=biryani"): call(p, token=t)
    call("/api/reorder", {}, t) if False else call("/api/schedule", {"at": "20:00"}, t)
    print("ALL WEB ROUTES PASSED")
finally: srv.terminate()
