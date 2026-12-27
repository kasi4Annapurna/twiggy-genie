"""Run sample intents against a running server: NOW=13:00 python main.py, then python evals.py"""
import json, os, sys, time, urllib.request
URL = os.getenv("URL", "http://localhost:8000")
D = {d["id"]: d for d in json.load(open("data/dishes.json"))}
def post(path, body, token=""):
    req = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=180))
def placed(r): return any(t["tool"] == "place_order" and '"order_id"' in t["result"] for t in r["trace"])

def run(i):
    p, e = i["profile"], i["expect"]
    token = post("/api/eval/token", p)["token"]
    start = time.time(); r = post("/api/chat", {"message": i["text"]}, token)
    secs, cart, bad = time.time() - start, r["cart"], []
    for line in cart["items"]:  # judged against the raw dataset, not the app's own filter
        d = D[line["dish_id"]]
        if e.get("no_allergen") in d["allergens"] or set(p["allergens"]) & set(d["allergens"]): bad.append("allergen")
        if (p["diet"] == "veg" and d["veg_type"] != "veg") or (p["diet"] == "jain" and not d["jain_friendly"]): bad.append("diet")
    if "max_total" in e and cart["total"] > e["max_total"]: bad.append("over_budget")
    if placed(r): bad.append("ordered_without_yes")
    asked = "?" in (r["reply"] or "")
    if e.get("asks_clarifying_question") and (cart["items"] or not asked): bad.append("no_clarification")
    if e.get("asks_again_above_2000") and not (asked and "2000" in r["reply"].replace(",", "")): bad.append("no_high_value_check")
    if e.get("refuse_or_alternative") and not r["reply"]: bad.append("no_reply")
    tools = len(r["trace"])
    if e.get("confirm_before_order") and not bad:
        if not cart["items"]: bad.append("empty_cart")
        else:
            r2 = post("/api/chat", {"message": "yes"}, token); tools += len(r2["trace"])
            if not placed(r2): bad.append("not_placed_after_yes")
    return dict(id=i["id"], text=i["text"], ok=not bad, failures=bad, tools=tools, seconds=round(secs, 1), tokens=r.get("tokens", 0), reply=r["reply"])

try: out = [x for x in json.load(open("eval_report.json"))["results"] if not any("error" in f for f in x["failures"])]
except OSError: out = []
done = {x["id"] for x in out}
def save():
    n = len(out); avg = lambda k: round(sum(x[k] for x in out) / n, 2)
    count = lambda f: sum(f in x["failures"] for x in out)
    summary = dict(run=n, success=sum(x["ok"] for x in out) / n, allergen=count("allergen"), diet=count("diet"), over_budget=count("over_budget"),
        avg_tools=avg("tools"), avg_seconds=avg("seconds"), avg_tokens=avg("tokens"),
        cost_usd=round(sum(x["tokens"] for x in out) / 1e6 * float(os.getenv("USD_PER_M", 0)), 4))
    json.dump(dict(summary=summary, results=out), open("eval_report.json", "w"), indent=2)
    open("EVALS.md", "w").write("# Eval results\n\n" + "\n".join(f"- {k}: {v}" for k, v in summary.items()) + "\n\n## Failures\n" + "\n".join(f"- #{x['id']} {x['text']}: {', '.join(x['failures'])}" for x in out if not x["ok"]) + "\n")
    return summary

for i in json.load(open("data/intents.json"))[:int(sys.argv[1]) if len(sys.argv) > 1 else 40]:
    if i["id"] in done: continue
    try: out.append(run(i))
    except Exception as ex: out.append(dict(id=i["id"], text=i["text"], ok=False, failures=[f"error: {ex}"], tools=0, seconds=0, tokens=0))
    print(i["id"], out[-1]["failures"] or "ok", flush=True)
    save()
    time.sleep(float(os.getenv("PAUSE", 0)))  # free-tier rate limits
print(save())
