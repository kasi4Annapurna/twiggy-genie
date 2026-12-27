# 🍛 Twiggy Genie
**Say what you're craving. The AI suggests, the code decides.**

Food ordering from a web chat or any MCP client, with diet, allergen and confirmation rules enforced on the server.

| | |
|---|---|
| **Live app** | https://twiggy-genie-46p9.onrender.com |
| **MCP endpoint** | https://twiggy-genie-46p9.onrender.com/mcp |
| **Test login** | `demo@example.com` / `TwiggyDemo2027` |

## Highlights
- 8 MCP tools over Streamable HTTP, with typed schemas and per-user tokens
- No order without a single-use confirmation ID
- Allergen and diet checks in code, not just in the prompt
- Streaming replies with a visible tool trace and live cart
- Voice, Hinglish, past-order memory, live tracking, time and weather suggestions

## Architecture
```mermaid
flowchart LR
  U[Web chat] --> G[Genie agent]
  G --> L[Groq LLM]
  G --> M[MCP server /mcp]
  X[MCP clients] --> M
  M --> R[Rules: core.py]
  R --> D[(SQLite)]
  J[Dataset: 120 restaurants, 3,000 dishes] --> R
```
More in [ARCHITECTURE.md](ARCHITECTURE.md).

**Stack:** Python, official MCP SDK, Starlette, SQLite, Groq (`gpt-oss-120b`, fallback `gpt-oss-20b`), HTML and JavaScript, Render.

## Setup
1. Install Python 3.10+.
2. Copy `.env.example` to `.env`:
```
LLM_API_KEY=your_groq_key
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-120b,openai/gpt-oss-20b
DEMO_EMAIL=demo@example.com
DEMO_PASSWORD=choose_a_password
```
3. Run `python start.py` and open http://localhost:8000.

## Get a test token
```
curl -X POST https://twiggy-genie-46p9.onrender.com/api/eval/token \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}'
```
Use it as `Authorization: Bearer <token>`.

## MCP tools
| Tool | Does |
|---|---|
| `search_restaurants` | Finds dishes safe for your profile |
| `get_menu` | Shows a restaurant's safe dishes |
| `add_to_cart` | Sets a dish quantity |
| `view_cart` | Shows items and total |
| `preview_order` | Returns a confirmation ID |
| `place_order` | Orders, only with a valid ID |
| `track_order` | Shows status |
| `cancel_order` | Cancels before preparation |

## REST API
| Method | Path |
|---|---|
| POST | `/api/signup`, `/api/login`, `/api/eval/token` |
| GET, PUT | `/api/profile` |
| GET | `/api/restaurants`, `/api/restaurants/{id}/menu` |
| GET, POST | `/api/cart` |
| POST | `/api/orders/preview`, `/api/orders`, `/api/orders/{id}/cancel` |
| GET | `/api/orders/{id}`, `/api/track/{id}` (SSE) |

## Feature status
| Requirement | Status |
|---|---|
| M1 Auth and profile | ✅ Built |
| M2 Commerce API | ✅ Built: filters, ETA, lifecycle, closed restaurants |
| M3 MCP server | ✅ Built. MCP Inspector connected to the live endpoint |
| M4 Genie agent | ⚠️ Built, with eval failures listed below |
| M5 Guardrails | ✅ Built |
| M6 Evals | ✅ 40 intents run |
| G1 Streaming and tool trace | ✅ Built |
| G2 Preference memory | ✅ Built |
| G3 Live tracking | ✅ Built |
| Bonus: voice, Hinglish, time and weather | ✅ Built (voice needs Chrome or Edge) |
| Bonus: group orders | ❌ Not built |

## Guardrails
- Allergen and diet checks run on search, menu, add, preview and place.
- The confirmation ID lasts 5 minutes, works once and is bound to user, cart and total.
- Orders above ₹2,000 or the profile budget need an extra confirmation flag.
- Restaurant descriptions are never sent to the model.

## Eval results
`python evals.py` (with the server running) reports success, violations, tool calls, latency, tokens and cost.

**First full run: 34 of 40 passed (85%).**

| Failure | Tests | Status |
|---|---|---|
| `empty_cart` | 1, 2, 8, 15, 29 | Not fixed yet |
| `no_high_value_check` | 5 | Not fixed yet |

No allergen, diet or budget violations were flagged. Tool calls, latency and cost were not saved in this run because it was interrupted before writing the report. The script now saves after every test.

## Tests
`test_units.py` (rules), `test_e2e.py` (guardrails over MCP), `test_web.py` (web routes).

## Limits and next steps
- Free hosting resets accounts and orders on restart. Next: Postgres.
- The free LLM quota can run out.
- An outside MCP client can set the high-value flag itself.
- Limits typed in chat use simple pattern matching.
- Order status is simulated, 30 seconds per step.
- Restaurants follow the dataset's opening hours (IST).

## AI usage log
- **Claude (AI):** generated the code, tests, UI and documentation, and fixed bugs found during development.
- **Me:** set up and ran the app, configured Groq, pushed to GitHub, deployed on Render, set up uptime monitoring, ran the evals and connected MCP Inspector.

Dish photos are illustrative. See `img/CREDITS.md` for Wikimedia credits where present.
