# Twiggy Genie | Architecture

| Document control | Value |
|---|---|
| Product release | V10.4 |
| Release baseline | `eea44be` |
| Last updated | 25 December 2026 |
| Document revision | 1.0 |
| Review status | Draft for maintainer review |
| Audience | Engineers, maintainers and technical reviewers |

This document describes the implemented demonstration system, its technical boundaries and design trade-offs. Read alongside the [project README](README.md).


## Contents

- [1. Architecture overview](#1-architecture-overview)
- [2. Component responsibilities](#2-component-responsibilities)
- [3. Main request flows](#3-main-request-flows)
- [4. Data model](#4-data-model)
- [5. REST and MCP interfaces](#5-rest-and-mcp-interfaces)
- [6. Security and guardrails](#6-security-and-guardrails)
- [7. Deployment and operations](#7-deployment-and-operations)
- [8. Design decisions and trade-offs](#8-design-decisions-and-trade-offs)
- [9. Future work](#9-future-work)
- [10. Architecture governance](#10-architecture-governance)

---

## 1. Architecture overview

```mermaid
flowchart TD
    U[User: text, voice, UI] --> F[Next.js frontend on Vercel]
    F --> V[Browser speech recognition and synthesis]
    F -->|HTTPS REST / streaming, bearer token| B[FastAPI on Render]
    B --> A[Gemini agent orchestration]
    A <-->|Model requests and responses| G[Gemini 2.5 Flash]
    A <-->|MCP tool calls and results| M[MCP server in backend]
    M -->|Authenticated commerce HTTP requests| B
    B --> S[Commerce validation and SQLAlchemy]
    S --> D[(Neon PostgreSQL)]
    F --> L[Geolocation and map services]
```

The frontend is responsible for interaction and presentation; the backend is the authority for authenticated user data and commerce state. Gemini interprets intent and proposes tool calls; it does not directly write database records. MCP provides a structured interface between the agent and commerce APIs. The MCP server is hosted with the FastAPI application, rather than as a separately deployed service.

## 2. Component responsibilities

| Component | Responsibility |
|---|---|
| `frontend/src/app/genie/page.tsx` | Workspace tabs, chat, commerce state, explicit approval UI and local navigation |
| `voice-controls.tsx` | Voice UI, orb, transcript and speech controls |
| `voice-engine.ts` | Recognition/synthesis lifecycle, continuous session and interruption behavior |
| `navigation-intent.ts` | Maps supported navigation phrases to local destinations |
| `backend/app/routers/` | Authenticated REST interface and streaming chat |
| `backend/app/agent/` | Gemini orchestration, bounded tool calls and conversation context |
| `backend/app/mcp_server/` | Tool definitions and authenticated commerce client |
| `backend/app/services/` | Domain validation and order/cart logic |
| `backend/app/models.py` | Relational data model |
| `backend/app/database.py` | Database connection and sessions |

## 3. Main request flows

### Discovery and conversation

```mermaid
sequenceDiagram
    actor U as User
    participant F as Frontend
    participant B as FastAPI / agent
    participant G as Gemini
    participant M as MCP tools
    participant D as PostgreSQL
    U->>F: Find spicy biryani
    F->>B: Authenticated chat request
    B->>G: Context and tool definitions
    G-->>B: Tool request
    B->>M: Invoke discovery tool
    M->>B: Authenticated catalog API
    B->>D: Query catalog
    D-->>B: Matching records
    B-->>M: Structured result
    M-->>B: Tool result
    B->>G: Tool result
    G-->>B: Natural-language answer
    B-->>F: Response and tool events
    F-->>U: Food cards and optional speech
```

Local page navigation is handled by the frontend when a supported phrase matches. It does not require Gemini to decide which tab to open. Non-navigation requests are sent to the backend. This avoids unnecessary model latency and prevents a textual answer from substituting for a page transition.

### Order approval

```mermaid
flowchart TD
    C[Cart with selected dishes] --> P[Preview order]
    P --> K[Validate cart, profile, availability and total]
    K --> Q[Show preview and request explicit approval]
    Q -->|Reject| N[Do not place order]
    Q -->|Explicit approve| R[Backend validates confirmation and cart state]
    R -->|Invalid or stale| E[Reject and refresh preview]
    R -->|Valid| O[Create order and order items]
    O --> T[Return order status and simulated tracking]
```

The frontend approval control remains important even when the assistant speaks the confirmation prompt. Prices and order state are determined by backend records. The confirmation record and cart version help guard against stale previews; the language model alone must not authorize checkout.

### Voice lifecycle

The browser waits for activation, listens for speech, dispatches a local navigation or chat request, speaks the response and continues listening. V10.4 aims to keep the session active across navigation and silence until logout or explicit disable/permission loss. Automatic interruption cancels ongoing speech when user speech is detected. Browser recognition and synthesized-audio echo filtering are best-effort, not a dedicated acoustic voice activity detection system. Logout releases microphone resources. These behaviors passed the final reported production checks.

## 4. Data model

```mermaid
erDiagram
    USERS ||--o| PROFILES : has
    USERS ||--o| CARTS : owns
    USERS ||--o{ ORDERS : places
    USERS ||--o{ ORDER_CONFIRMATIONS : authorizes
    USERS ||--o{ CHAT_ARCHIVES : owns
    RESTAURANTS ||--o{ DISHES : offers
    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : references
    ORDERS ||--o{ ORDER_ITEMS : contains
    DISHES ||--o{ ORDER_ITEMS : references
    CARTS ||--o{ ORDER_CONFIRMATIONS : previews
```

| Table | Purpose |
|---|---|
| `users` | Identity, password hash and login lockout state |
| `profiles` | City, delivery address, coordinates, diet, allergens and budget |
| `restaurants` | Restaurant catalog and availability |
| `dishes` | Menu entries, price and food attributes |
| `carts` | Per-user cart and version |
| `cart_items` | Dish references and quantities |
| `orders` | User order and simulated delivery status |
| `order_items` | Ordered dishes and purchase details |
| `order_confirmations` | Preview/approval state associated with user and cart |
| `chat_archives` | User-scoped archived conversations |

The seeded demonstration catalog was reported as 120 restaurants and 3,000 dishes across six cities. Cloud and local databases are separate. Chat archives persist completed backend conversations; complete persistence of local-only voice/navigation events has not been established.

## 5. REST and MCP interfaces

The following inventory is carried forward from the V9.3.8 backend documentation. V10.4 was a frontend-only release; compare with the final repository and original brief before certifying exact contract compliance.

| Method | Path |
|---|---|
| GET | `/api/health` |
| POST | `/api/auth/signup`, `/api/auth/login`, `/api/eval/token` |
| GET, PUT | `/api/profile` |
| GET | `/api/restaurants`, `/api/restaurants/{restaurant_id}/menu` |
| GET, DELETE | `/api/cart` |
| POST | `/api/cart/items` |
| PUT, DELETE | `/api/cart/items/{dish_id}` |
| POST | `/api/orders/preview`, `/api/orders/place` |
| GET | `/api/orders`, `/api/orders/{order_id}` |
| POST | `/api/orders/{order_id}/cancel` |
| POST | `/api/chat`, `/api/chat/stream` |
| GET | `/api/chat/history`, `/api/chat/history/{conversation_id}` |

MCP endpoint: `/mcp`. Documented tool names:

- `search_restaurants`, `get_menu`
- `add_to_cart`, `view_cart`, `update_cart_item`, `remove_from_cart`, `clear_cart`
- `preview_order`, `place_order`, `track_order`, `cancel_order`, `list_orders`

## 6. Security and guardrails

Authentication uses password hashing and signed JWT bearer tokens. Authenticated commerce operations are scoped to the user, including MCP calls forwarded to the backend. V9.4 introduced failed-login counters and a temporary lock after three failed attempts (five hours), with reset on successful login or expiry. This policy can also be abused to lock out legitimate users; production hardening should consider rate limits and recovery mechanisms.

Commerce validation includes diet/allergen compatibility, availability, cart constraints, location and explicit approval. City-wide simulated delivery was selected instead of a hard five-kilometer cutoff. CORS restricts configured browser origins; secrets belong in server-side environment variables. The frontend public API base URL is not a secret. The health endpoint is a basic application health check, not proof of database readiness. Full security audit and Git-history secret scanning remain separate submission checks.

## 7. Deployment and operations

Vercel serves the Next.js application. Render runs FastAPI and the colocated MCP server; Neon hosts PostgreSQL. The browser communicates with the public backend over HTTPS. The backend connects to Gemini and Neon using private credentials. Local development uses ports 3000 and 8000. Cloud configuration supplies the backend URL, database connection, CORS origins and model credentials. GitHub main-branch pushes trigger the configured deployments.

The final frontend commit `eea44be` changed four files: workspace page, voice controls, navigation parser and new voice engine. Vercel reported Ready in 17 seconds. The developer reported all ten final production functional tests passing. No independent load or uptime guarantee is implied.

## 8. Design decisions and trade-offs

| Decision | Benefit | Cost / limitation |
|---|---|---|
| Gemini plus MCP rather than direct model database access | Structured tool boundary and reusable commerce logic | Extra orchestration and network latency |
| Backend-owned order validation | Predictable prices and explicit approval | More state and confirmation handling |
| PostgreSQL relational model | Referential integrity and transactional commerce | Schema evolution needs migrations |
| Local navigation parser | Fast deterministic page changes | Phrase aliases and speech recognition errors require testing |
| Browser speech APIs | No separate audio infrastructure | Browser-dependent recognition, echo and interruption limitations |
| City-wide simulated delivery | Larger demo catalog | Not a real logistics model |
| Separate managed cloud services | Simple deployment and independent frontend/backend releases | Cold starts, quotas and cross-origin configuration |
| Archived backend conversations | History survives refresh | Local-only events need additional persistence verification |

## 9. Future work

Add automated end-to-end voice and order tests, stronger rate limiting, migration management, monitoring and database readiness checks. Improve accessibility, browser compatibility, speech interruption accuracy and complete conversation persistence. Introduce real payments and fulfillment only after implementing appropriate security, idempotency and operational controls.

## 10. Architecture governance

Review this document whenever an API contract, data model, authentication policy, tool boundary or deployment topology changes. Record the rationale, alternatives, consequences and verification evidence in the relevant change. Keep diagrams synchronized with implementation. The release owner should review contract compliance against the original brief before submission.

| Review area | Open verification |
|---|---|
| API and MCP contracts | Compare final source with original specification |
| Data model | Verify relationship cardinalities and constraints against deployed schema |
| Voice lifecycle | Cross-browser and long-session reliability |
| Security | Secret-history scan, authorization and concurrency testing |
| Operations | Availability, cold starts and recovery procedures |

