# Twiggy Genie

|Document control|Value|
|-|-|
|Product release|V10.4|
|Release baseline|`eea44be`|
|Last updated|25 December 2026|
|Document revision|1.0|
|Review status|Draft for maintainer review|
|Audience|Developers, reviewers and evaluators|

A conversational, voice-enabled food discovery and ordering application. Genie helps users discover dishes, manage a cart, preview and explicitly approve orders, and track simulated deliveries through text or voice.

* Live: https://mytwiggygenie.vercel.app
* Repository: https://github.com/Yaswanth-2615/Twiggy-Genie
* Backend health: https://twiggy-genie-9yue.onrender.com/api/health
* Release: `eea44be` (25 December 2026)
* Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)



## Contents

* [1. Problem and approach](#1-problem-and-approach)
* [2. Technology stack](#2-technology-stack)
* [3. Engineering history and release milestones](#3-engineering-history-and-release-milestones)
* [4. Features and status](#4-features-and-status)
* [5. Repository layout](#5-repository-layout)
* [6. Local development setup](#6-local-development-setup)
* [7. Demo access and evaluation](#7-demo-access-and-evaluation)
* [8. Testing](#8-testing)
* [9. Cloud deployment](#9-cloud-deployment)
* [10. AI-assisted engineering log](#10-ai-assisted-engineering-log)
* [11. Limitations and next steps](#11-limitations-and-next-steps)
* [12. Release acceptance checklist](#12-release-acceptance-checklist)
* [13. Documentation maintenance](#13-documentation-maintenance)

\---

## 1\. Problem and approach

Traditional food ordering requires repeated searching, filtering and navigation. Twiggy Genie combines a conventional food browsing interface with an AI assistant that understands natural-language requests and invokes controlled commerce tools. The backend, rather than the language model, owns prices, cart state, validation and order creation. The catalog and delivery workflow are demonstrations, not real restaurant fulfillment or payment processing.

## 2\. Technology stack

|Layer|Technology|
|-|-|
|Frontend|Next.js 16.5.3, React, TypeScript, CSS|
|Voice|Browser Speech Recognition and Speech Synthesis APIs|
|Backend|Python, FastAPI, Uvicorn, SQLAlchemy, psycopg|
|AI|Google Gemini 2.5 Flash, Model Context Protocol (MCP)|
|Database|PostgreSQL, hosted on Neon|
|Location|Browser geolocation, Leaflet/OpenStreetMap, reverse geocoding|
|Hosting|Vercel frontend, Render backend, Neon database|
|Quality|pytest, TypeScript compiler, ESLint, Next.js production build, manual regression tests|

## 3\. Engineering history and release milestones

|Phase|Work completed|
|-|-|
|Foundation|Established Python backend, PostgreSQL models, catalog data, authentication, user preferences and commerce APIs.|
|AI integration|Connected Gemini to MCP commerce tools; added tool execution, conversational responses and ordering guardrails.|
|Commerce experience|Built food search, menus, cart quantity changes, order preview, explicit approval, order history, cancellation and simulated tracking.|
|Frontend evolution|Iteratively developed the Next.js workspace, authentication screens, food cards, filters and chat interface.|
|V8.2|Added database-backed chat archives for completed backend conversations.|
|V9.0–V9.2|Introduced food-first interface, golden Quantum Orb, delivery location controls, catalog browsing and representative food artwork. Fixed browse and cart integration issues.|
|V9.3.1–V9.3.5|Refined search, dietary and budget filters, and city-wide simulated delivery; retained compatibility and checkout validation.|
|V9.3.6|Adapted database configuration and dependencies for Linux cloud hosting; deployed Next.js on Vercel, FastAPI on Render and PostgreSQL on Neon.|
|V9.3.7–V9.4|Improved signup location selection, authentication feedback, login lockout and voice navigation.|
|V10–V10.4|Rebuilt voice session handling; added continuous listening, automatic interruption, spoken order responses and navigation aliases. Preserved working commerce flows.|
|Final deployment|Backed up source, passed TypeScript/lint/build, committed four frontend files, pushed `eea44be`, and verified Vercel production Ready in 17 seconds. Developer reported 10/10 live functional checks.|

## 4\. Features and status

|Feature|Status|
|-|-|
|Signup, login, profile and location|Implemented|
|Catalog, dietary/spice/budget filtering|Implemented|
|Gemini conversational discovery via MCP|Implemented|
|Cart and explicit order approval|Implemented|
|Order history, cancellation and tracking|Implemented; simulated fulfillment|
|Wake phrase, continuous listening, interruption|Passed final live checks in tested browser|
|Voice navigation and spoken order responses|Passed final live checks|
|Chat history after refresh|Passed final live check; not every local-only utterance verified as archived|
|Real payments and restaurant integration|Not implemented|
|Cross-browser voice support, load/security audit|Not comprehensively verified|

## 5\. Repository layout

```text
backend/
  app/
    agent/          Gemini orchestration and configuration
    mcp\\\\\\\_server/     MCP tools and authenticated commerce client
    routers/        REST endpoints
    services/       Commerce logic
    models.py       SQLAlchemy data models
    database.py     Database configuration
    main.py         FastAPI application
  tests/            Backend tests
  requirements.txt
frontend/
  src/app/genie/    Main workspace
  src/components/   UI, authentication and voice controls
  src/lib/          API helpers, voice engine, navigation intent
  public/           Food artwork and static assets
data/               Catalog seed data
```

## 6\. Local development setup

Prerequisites: Git, Python 3.13 (tested environment), Node.js compatible with Next.js 16, npm, PostgreSQL and a Gemini API key.

```cmd
git clone https://github.com/Yaswanth-2615/Twiggy-Genie.git
cd Twiggy-Genie
python -m venv .venv
.venv\\\\\\\\Scripts\\\\\\\\activate
python -m pip install -r backend/requirements.txt
```

Create a root `.env` using the example below (or the repository's verified `.env.example`). Create a PostgreSQL database first. Never commit actual secrets.

```dotenv
DATABASE\\\\\\\_URL=postgresql://USER:PASSWORD@localhost:5432/twiggy\\\\\\\_genie
GEMINI\\\\\\\_API\\\\\\\_KEY=replace\\\\\\\_me
GEMINI\\\\\\\_MODEL=gemini-2.5-flash
JWT\\\\\\\_SECRET=replace\\\\\\\_with\\\\\\\_a\\\\\\\_random\\\\\\\_secret\\\\\\\_at\\\\\\\_least\\\\\\\_32\\\\\\\_characters
ACCESS\\\\\\\_TOKEN\\\\\\\_EXPIRE\\\\\\\_MINUTES=60
MCP\\\\\\\_SERVER\\\\\\\_URL=http://127.0.0.1:8000/mcp
COMMERCE\\\\\\\_API\\\\\\\_BASE\\\\\\\_URL=http://127.0.0.1:8000
AGENT\\\\\\\_MAXIMUM\\\\\\\_TOOL\\\\\\\_CALLS=12
AGENT\\\\\\\_MAXIMUM\\\\\\\_HISTORY\\\\\\\_MESSAGES=30
CORS\\\\\\\_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

Initialize and seed the database using the project's initialization functions (check current source before running against any existing database):

```cmd
python -c "from backend.app.init\\\\\\\_db import initialize\\\\\\\_database; initialize\\\\\\\_database()"
python -c "from backend.app.seed import seed\\\\\\\_database; seed\\\\\\\_database()"
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

In a second CMD window, from the repository root:

```cmd
cd frontend
npm ci
```

Create `frontend/.env.local` with `NEXT\\\\\\\_PUBLIC\\\\\\\_API\\\\\\\_BASE\\\\\\\_URL=http://127.0.0.1:8000`, then run `npm run dev`. Open http://localhost:3000. Backend API docs are normally at http://127.0.0.1:8000/docs.

## 7\. Demo access and evaluation

**Submission preparation required:** create a dedicated, non-privileged demo account on the live application and replace the placeholders below with verified demo-only credentials. Do not use a personal account, database password or API key. Treat published demo credentials as public.

* Email: `REPLACE\\\\\\\_WITH\\\\\\\_DEMO\\\\\\\_EMAIL`
* Password: `REPLACE\\\\\\\_WITH\\\\\\\_DEMO\\\\\\\_PASSWORD`

Demo flow: sign in, allow microphone access, say “Hey Genie”, request a dish, add it to the cart, preview the order, explicitly approve it using the confirmation control, inspect Orders, open Chat and refresh, then log out. Try interrupting Genie while it speaks. Use a supported browser such as Chrome and one active microphone tab.

## 8\. Testing

```cmd
python -m pytest backend/tests -q
cd frontend
npx tsc --noEmit
npm run lint
npm run build
npm run start
```

Earlier V9.4 backend regression run: 109 tests passed (reported local result). Final V10.4 frontend compiler, lint and production build passed. Final production manual results, reported by the project developer:

|Check|Result|
|-|-|
|Login and homepage|PASS|
|Hey Genie activation|PASS|
|Continuous listening|PASS|
|Automatic interruption|PASS|
|All page navigation|PASS|
|Food discovery and cart|PASS|
|Spoken order confirmation|PASS|
|Order completion response|PASS|
|Chat history after refresh|PASS|
|Logout releases microphone|PASS|

These are functional checks, not proof of exhaustive security, browser compatibility or reliability.

## 9\. Cloud deployment

1. Neon: provision PostgreSQL, initialize schema and seed catalog; configure the backend database URL privately.
2. Render: install `backend/requirements.txt`; start `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`; use `/api/health` as health path. Set secrets and allowed frontend origins in the dashboard. Internal MCP and commerce URLs point to the running backend port.
3. Vercel: import GitHub repository, set root directory to `frontend`, and set `NEXT\\\\\\\_PUBLIC\\\\\\\_API\\\\\\\_BASE\\\\\\\_URL=https://twiggy-genie-9yue.onrender.com`.
4. Push reviewed commits to `main`; verify deployment and run live smoke tests. Free hosting can have cold starts and quotas. Keep services and credentials valid through the evaluation period.

## 10\. AI-assisted engineering log

ChatGPT was used throughout development for architecture planning, code drafting and patch suggestions, debugging, UI iteration, test planning and deployment guidance. Gemini is the application's runtime AI, not the same as the development assistant. The developer executed local commands, installed and reviewed changes, supplied screenshots and logs, tested behavior, configured cloud services and pushed releases. Representative AI-assisted iterations included catalog filters, location handling, database/cloud compatibility, authentication lockout, voice recognition lifecycle, navigation aliases and order narration. Some suggested voice patches failed manual regression tests and were revised or reverted. AI-generated suggestions were not assumed correct without testing. This is a phase-level summary, not an exhaustive prompt transcript.

## 11\. Limitations and next steps

Browser speech recognition can mishear commands or capture synthesized speech; voice interruption is best-effort. Chat archive coverage for local-only navigation/greetings needs verification. Improve automated voice and concurrency tests, secret-history auditing, observability, database migrations, accessibility and cross-browser support. Add real restaurant/payment integration only with appropriate operational and security controls.

## 12\. Release acceptance checklist

|Gate|Evidence / status|
|-|-|
|Source release|`eea44be` pushed to `main`|
|Frontend build and deployment|Passed; Vercel Ready|
|Production functional smoke test|10/10 reported passed|
|Repository visibility and creation date|Pending verification against brief|
|Demo credentials and incognito access|Pending verification|
|`.env.example` and secret-history audit|Pending verification|
|Required API and MCP contracts|Pending comparison with original brief|
|Hosting through 31 January 2027|Operational commitment; monitor availability|
|Author review and submission declaration|Pending author review|

## 13\. Documentation maintenance

Update this README and [ARCHITECTURE.md](ARCHITECTURE.md) in the same change as any affected interface, deployment setting or architectural decision. Record the release commit and test evidence; never publish private credentials or claim unexecuted tests. Review setup instructions on a clean checkout before each release.





## 14\. Demo Access



Live Website: https://mytwiggygenie.vercel.app



Use the following demo credentials to explore the application

without creating a new account.



\- Email: demo@gmail.com

\- Password: demo@2004



Alternatively, create a new account using the Sign Up page.

