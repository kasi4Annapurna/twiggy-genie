# Architecture
```mermaid
flowchart LR
  Browser -->|/api/chat| Genie
  Genie -->|tool calls| LLM
  Genie -->|MCP, user bearer token| MCP[MCP server /mcp]
  External[Claude / Cursor] --> MCP
  MCP --> Core[core.py: rules] --> DB[(SQLite)]
  Data[dataset JSON] --> Core
```
## Data model
users(token, email, pw, profile), carts(token, items), confirms(id, token, cart, total, expires, created, used), orders(id, token, cart, total, created, cancelled)

## Decisions and trade-offs
- Confirmation id is stored server side: 5 min expiry, single use, bound to user, cart and total. A prompt cannot bypass it.
- Genie also requires a "yes" sent after the preview. External MCP clients are trusted to ask their user.
- Diet and allergen checks run on search, menu, add, preview and place.
- Restaurant descriptions never reach the model. Dish names still do, truncated to 80 characters.
- One process and SQLite: simple to deploy, does not scale out. Bearer tokens do not expire.
