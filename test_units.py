import os, tempfile, time
os.environ.update(DB=tempfile.mktemp(), NOW="13:00")
import core

def fails(fn):
    try: fn()
    except ValueError: return True

new = lambda **k: core.create_user(dict(dict(diet="nonveg", allergens=[], city="Pune"), **k))
t = new()
core.limit(t, "veg dinner under 300, no peanuts, allergic to tree nuts")
p = core.user(t)
assert p["diet"] == "veg" and p["cap"] == 300 and {"peanut", "tree_nut"} <= set(p["allergens"])
assert all(x["price"] <= 300 for x in [core.search(t, max_price=300)["results"][0]])
dear = next(d for d in core.available(p) if d["price"] > 300)
assert fails(lambda: core.add(t, dear["id"])), "stated cap ignored"
assert fails(lambda: new(diet="paleo")) and fails(lambda: new(city="Nowhere"))
assert fails(lambda: core.cart("bad-token"))
os.environ["NOW"] = "03:00"
assert not core.is_open(dict(is_open=True, open_hours="10:00-23:00"))
assert core.is_open(dict(is_open=True, open_hours="18:00-04:00"))
assert not core.is_open(dict(is_open=False, open_hours="00:00-24:00"))
other = new()
assert fails(lambda: core.track(other, "nope"))
os.environ["NOW"] = "13:00"
c = new(city="Pune")
r = core.compare(c, "a")
assert r["cheapest"]["price"] <= r["top_rated"]["price"] and r["fastest"]["eta_min"] <= r["cheapest"]["eta_min"]
assert core.taste(c) == {} and fails(lambda: core.reorder(c)) and fails(lambda: core.schedule(c, {"at": "25:00"}))
d = next(core.available(core.user(c)))
core.add(c, d["id"]); core.place(c, core.preview(c)["confirmation_id"], True)
assert core.taste(c)["favourites"] == [d["name"]] and core.reorder(c)["items"][0]["dish_id"] == d["id"]
m = new(diet="veg", allergens=["peanut", "dairy"])
core.weather = lambda city: {"precipitation": 2, "temperature_2m": 24}
r = core.cravings(m)
assert r["why"] == "It is raining" and r["picks"]
assert all(core.safe(core.D[v["dish_id"]], core.user(m)) for v in r["picks"] + core.cravings(m, True)["picks"])
print("rain picks:", [v["dish"] for v in r["picks"]])
v = new(city="Mumbai")
assert any(x["dish"].startswith("Veg Dum Biryani") for x in core.search(v, "veg biryani")["results"])
os.environ["NOW"] = "05:00"  # some Mumbai places run until 02:00
assert "closed now" in core.status(v) and "10:00" in core.status(v)
assert core.search(v)["results"] == [] and "closed now" in core.cravings(v)["why"]
for clock, label in (("00:18", "closed now"), ("08:00", "closed now"), ("13:00", "Lunch"), ("17:00", "Snack"), ("20:00", "Dinner")):
    os.environ["NOW"] = clock
    core.weather = lambda city: None
    why = core.cravings(new(city="Bengaluru"))["why"]
    assert label in why, (clock, why)
os.environ["NOW"] = "00:18"
r = core.cravings(new(city="Mumbai"))
assert r["why"] == "Late night" and r["picks"]
print("ALL PASSED")
