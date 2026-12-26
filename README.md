# Twiggy Genie

Quick start: `python start.py`
1. The official dataset is in `data/`.
2. `pip install -r requirements.txt`, export the vars in `.env.example`, run `python main.py`.
3. Test token: `curl -X POST localhost:8000/api/eval/token -d '{"diet":"veg","allergens":["peanut"],"city":"<city>","budget":500}'`
4. MCP: `<url>/mcp`, header `Authorization: Bearer <token>`.

Features: voice, Hinglish, past-order suggestions, live tracking (SSE). Tests: `python test_e2e.py`.
Evals: `python evals.py` with the server running (results in EVALS.md).
Not done yet: reply streaming, group orders.
