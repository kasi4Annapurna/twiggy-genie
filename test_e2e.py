"""Guardrails and confirmation flow over real MCP HTTP, on fixture data."""
import asyncio, json, os, subprocess, sys, tempfile, time, urllib.request
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
tmp, URL = tempfile.mkdtemp(), "http://127.0.0.1:8765"
dish = lambda i, price, allergens: dict(id=i, restaurant_id="r1", name=i, price=price, veg_type="veg", spice_level=1, allergens=allergens)
json.dump([dict(id="r1", name="A", city="X", lat=1, lng=1, rating=4, is_open=True, open_hours="00:00-24:00")], open(f"{tmp}/restaurants.json", "w"))
json.dump([dish("ok", 100, []), dish("nut", 100, ["peanut"]), dish("big", 2500, [])], open(f"{tmp}/dishes.json", "w"))

async def main():
    body = json.dumps(dict(diet="veg", allergens=["peanuts"], city="X", budget=5000)).encode()
    token = json.load(urllib.request.urlopen(f"{URL}/api/eval/token", body))["token"]
    async with streamablehttp_client(f"{URL}/mcp", headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            async def call(name, **a):
                res = await s.call_tool(name, a)
                return res.isError, res.content[0].text
            assert (await call("add_to_cart", dish_id="nut"))[0], "allergen added"
            assert (await call("place_order", confirmation_id="fake"))[0], "ordered without preview"
            await call("add_to_cart", dish_id="ok")
            cid = json.loads((await call("preview_order"))[1])["confirmation_id"]
            await call("add_to_cart", dish_id="ok", qty=2)
            assert (await call("place_order", confirmation_id=cid))[0], "stale id accepted"
            cid = json.loads((await call("preview_order"))[1])["confirmation_id"]
            assert not (await call("place_order", confirmation_id=cid))[0]
            assert (await call("place_order", confirmation_id=cid))[0], "id reused"
            await call("add_to_cart", dish_id="big")
            cid = json.loads((await call("preview_order"))[1])["confirmation_id"]
            assert (await call("place_order", confirmation_id=cid))[0], "over 2000 not re-asked"
    print("ALL PASSED")

server = subprocess.Popen([sys.executable, "main.py"], env=dict(os.environ, DATA=tmp, DB=f"{tmp}/t.db", PORT="8765"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(3); asyncio.run(main())
finally: server.terminate()
