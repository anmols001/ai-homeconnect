# AI HomeConnect

A broker-free rental platform. Tenants rent straight from owners and see homes ranked by how well each one fits them, with the reasons. Owner and tenant review each other after a real stay, and neither sees the other's review until both are in.

*Final-year project. Listings marked "sample" are made-up data, not real homes.*

## What it does

| For tenants | For owners | For admins |
|---|---|---|
| Search by budget, office, commute, household. Or type "2 BHK in Noida under 25k near metro" | List homes for free, with house rules | Verify owners (✓ badge) |
| Fit score out of 100, with reasons and trade-offs | Add a tenant to a stay and close it at move-out | Review homes reported as brokers or fake (3 reports hide a home) |
| Homes whose rules would refuse you are hidden (bachelors, veg only, pets) | Get verified with a bill or property tax ID | Analytics: searches, budgets, cities, most-saved homes |
| Move-in money (deposit), or EMI, income needed and 5-year value | Two-way review record | Import listings from CSV |
| **Notes from past tenants**: water hours, power cuts, monsoon flooding, phone signal, noise | Link a stay to a listed home so tenants' notes attach to it | |
| **"To see more homes" tips**: the smallest change (budget, commute, a must-have) that adds homes within your limits | Cancel a stay added by mistake | |
| **Flatmate match** with reasons; contact shown only when both say yes | | |
| Save, compare up to 3, map with 5/10/15 km rings | | |
| Two-way blind reviews and a public record | | |

## Architecture

```mermaid
flowchart LR
  B[Browser<br/>React + Vite] -->|/api/* JSON, session cookie| S[FastAPI server.py]
  S --> A[app.py<br/>search, text parser]
  S --> W[built website<br/>frontend/dist]
  A --> SC[scoring.py<br/>10 sub-scores, weights,<br/>taste boost, reasons]
  A --> L[listings.py<br/>homes, rules, saves, reports]
  A --> AC[accounts.py<br/>login, stays, blind reviews]
  A --> AD[admin.py<br/>verify, reports, analytics, CSV]
  A --> FM[flatmates.py<br/>habit matching, mutual interest]
  A --> TP[tips.py<br/>what would change my result]
  L & AC & AD & FM --> DB[(SQLite<br/>app.db)]
```

- **Ranking** (`backend/scoring.py`): filter by mode, city, budget (up to 1.25×), BHK, furnishing, house rules. Then a weighted average of 10 sub-scores (budget, commute, schools, safety, transit, green, lifestyle, growth, amenities, space), plus up to +6 for homes like ones you saved. The top strengths and trade-offs are returned as plain text.
- **Reviews** (`backend/accounts.py`): owner adds stay → tenant confirms → either side marks moved out → both answer fixed questions. Reviews are revealed when both are in, or 14 days after move-out. For a stay linked to a listed home, the tenant also answers facts about the home (water, power cuts, monsoon, signal, noise). These are kept apart from the owner's record and shown, averaged, on the home in search.
- **Tips** (`backend/tips.py`): re-runs the search with one setting relaxed (budget up to +30%, commute up to +30 min, dropping a must-have, any size or furnishing) and counts extra homes within the stated budget and commute. Homes up to 25% over budget are still ranked but do not count.
- **Flatmates** (`backend/flatmates.py`): six sub-scores (sleep, food, smoking, tidiness, guests, budget) with weights, strengths and trade-offs, like home ranking. Hard rules hide a smoker-indoors vs smoke-free pairing and same-gender-only preferences, in both directions.
- **Security**: passwords hashed with PBKDF2-SHA256 (310k rounds, salted); sessions as random tokens in an httpOnly, SameSite=Lax cookie (only a hash is stored); login rate limit; input validated with Pydantic; admins made only from the command line.

## Run it locally (about 5 minutes)

You need Python 3.9+ and Node 20+.

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The database (`backend/data/app.db`) is created on first run, with 232 sample homes.

**Make yourself an admin:** sign up on the site, then run `.venv/bin/python make_admin.py you@example.com` in `backend`, and log in again.

## Tests

```bash
cd backend && .venv/bin/pytest -q        # 37 tests: scoring, login, reviews, living notes, listings, rules, admin, parser, costs, tips, flatmates, metrics
cd frontend && npm run lint && npm run build
```

GitHub Actions runs both on every push (`.github/workflows/ci.yml`).

## Evaluating the ranking (user study)

`backend/evaluate.py` compares our ranking with a "cheapest first" baseline using **Precision@5** and **NDCG@10**. See `backend/eval/README.md` for the file format. The example files there only show the format; they are not results.

## Deploying

One Docker container serves the website and the API on the same address, so login cookies work without extra setup.

```bash
docker build -t homeconnect .
docker run -p 8000:8000 -v homeconnect-data:/data homeconnect
```

The database must sit on a **persistent volume** (`/data`). Hosts that wipe the disk on every restart, such as Render's free tier, will lose all accounts. Hosts with volumes include Railway and Fly.io, or Render with a paid disk. The container sets `COOKIE_SECURE=1`, so the site must be served over https, which these hosts do automatically.

### Email for "forgot password"

Without these settings, the reset link is printed in the server log instead of emailed, which is enough for development and demos.
To send real email, set these on the host (any SMTP service works, for example a Gmail app password, Brevo or Amazon SES):

| Variable | Meaning |
|---|---|
| `SMTP_HOST`, `SMTP_PORT` | Mail server and port (default port 587, with STARTTLS) |
| `SMTP_USER`, `SMTP_PASSWORD` | Login for that server |
| `SMTP_FROM` | The "From" address (defaults to `SMTP_USER`) |
| `SITE_URL` | Your public address, such as `https://homeconnect.example.com`, so the link in the email points at the live site |
| `HC_DOCS` | Set to `1` to turn on the API docs page at `/docs` (off by default, because it lists every endpoint) |

## Project layout

```
backend/   app.py (API) · server.py (production) · scoring.py · listings.py · accounts.py · admin.py
           nlp.py (text search) · costs.py (EMI, deposit) · tips.py · flatmates.py · evaluate.py · seed.py
           make_admin.py · reset_password.py · test_*.py
frontend/  src/: Landing, Search, HomeMap, Flatmates, Auth, Account, OwnerHomes, Admin, api.ts, index.css
```

## Known limits and future work

- Sample listings are synthetic. Locality ratings (schools, safety, transit) are made up and need real data.
- Commute is straight-line distance × 1.35, not real routes.
- Flatmate matching has no messaging: after both people say yes, they contact each other by email.
- Notes about a home only exist for homes whose owner links stays to a listing, and sample homes have none.
- "Forgot password" emails a one-time link (30 minutes, one use). It needs the `SMTP_*` settings above to send real email, and the limit of 3 reset emails per account per hour is kept per account, not per visitor. `python reset_password.py EMAIL` still works as a manual fallback.
- Text search is rule-based. The next step is an LLM with a strict JSON schema, keeping the rules as a fallback.
- Learned ranking (LightGBM LambdaRank) and collaborative filtering need real click and save data first.
