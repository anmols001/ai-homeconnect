# Hand-off: AI HomeConnect

Written 2 Dec 2026. For anyone (or any Claude session) picking this up. Setup and architecture are in `README.md`.

## 1. Goal

A **final-year project**: a broker-free rental platform for Indian metros (Delhi NCR, Bengaluru, Hyderabad).

- Tenants rent straight from owners and see homes ranked by how well each fits them, with plain reasons.
- Owner and tenant review each other after a real stay. Reviews stay hidden until both are in.
- **The pitch against NoBroker-style apps:** they remove the broker, we remove the guesswork. Notes from past tenants, house rules before the visit, verified two-way history, and flatmate matching.
- It must be defensible in a viva: the author has to explain every part, and no result may be invented.

## 2. Where things stand

**Every planned feature is built and works locally.** 37 backend tests pass, the frontend lints and builds clean, and each feature was exercised in the browser. All work is committed on `main` (5 commits, clean tree). **It is not deployed, not on GitHub, and has had no real users.**

Built: ranked search with reasons, text search, house-rule filtering, rent/buy money figures, map, compare, saves, "what would change my result" tips, login and account settings, owner listings and verification, stays and blind two-way reviews, notes from past tenants (water, power cuts, monsoon, signal, noise), flatmate matching, admin page (verify, reports, analytics, CSV import), evaluation script, Dockerfile and CI file.

Run it:

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app:app --port 8000           # terminal 1
cd frontend && npm install && npm run dev       # terminal 2 -> http://localhost:5173
cd backend && .venv/bin/pytest -q               # 37 tests
```

Dev servers from this session may still be running on ports 5173 and 8000. Stop them with `lsof -ti tcp:5173,8000 | xargs kill`.

**The local database holds demo data** (`backend/data/app.db`, git-ignored): `ravi.demo@example.com` (owner and admin), `meera.demo@example.com` and `neha.demo@example.com` (tenants), two stays and a flatmate pair. Their passwords were throwaway and are not recorded. Reset one with `cd backend && .venv/bin/python reset_password.py EMAIL`. Delete the file to start clean; it is rebuilt with 232 sample homes.

## 3. Files involved

**Backend** (`backend/`)

| File | Role |
|---|---|
| `scoring.py` | The ranking: filters, 10 sub-scores, weights, taste boost, reasons, house-rule filter |
| `accounts.py` | Login, sessions, stays, blind reviews, living notes, password and name change, DB upgrades |
| `listings.py` | Homes in SQLite, house rules, saves, broker reports |
| `flatmates.py` | Habit matching and mutual interest |
| `tips.py` | "What would change my result" |
| `admin.py` | Verification, reports, analytics, CSV import |
| `nlp.py`, `costs.py` | Rule-based text search; EMI and deposit figures |
| `app.py`, `server.py` | API wiring; production entry that serves the site and API together |
| `seed.py` | Makes the 232 **sample** homes and office hubs |
| `evaluate.py`, `eval/` | Precision@5 and NDCG@10 vs a cheapest-first baseline; `eval/example_*` show the format only |
| `make_admin.py`, `reset_password.py` | Command-line admin tools |
| `test_scoring.py`, `test_accounts.py`, `test_features.py`, `test_social.py` | The 37 tests |

**Frontend** (`frontend/src/`): `App.tsx` (hash routes), `Landing`, `Search`, `HomeMap`, `Flatmates`, `Auth`, `Account`, `OwnerHomes`, `Admin`, `api.ts`, `index.css`.

**Project root:** `README.md`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `.gitignore`, this file.

## 4. What changed (in order)

1. **`b7da317`**: scoring engine, 232 sample homes, search page, login, two-way reviews. Reviews are blind until both are in, or 14 days after move-out.
2. **`e16291a`**: homes moved from a JSON file into SQLite. House rules, saves in the account, broker reports (3 hide a home), admin tools, text search, EMI/deposit figures, evaluation script.
3. **`be3438f`**: frontend for all of the above, map, deployment files, README.
4. **`8bcdb99`**: notes from past tenants, tips, flatmate matching, account settings. **Behaviour change:** "Must-haves" now hide homes that lack them (before, they only changed the score).
5. **`a90dd84`**: fonts switched to Boska (headings) and Switzer (body) from Fontshare.

The look was redesigned along the way (plain dashboard to a calm pink, serif style with animations) to avoid an "AI-made" feel. It was also decided to stay a **website only**, with no installable app. The app icons made for that were deleted.

## 5. What failed, and why

| What | Why | Outcome |
|---|---|---|
| Browser preview showed the **old** site after edits | Dev servers started from the earlier scratch folder kept running on 5173 and 8000, and the preview tool relaunched from there | Killed them, restarted from `~/ai-homeconnect`. If a page looks stale, check which folder the server runs from: `lsof -a -p $(lsof -ti tcp:5173 -sTCP:LISTEN) -d cwd` |
| Fonts: one Fontshare request for two families loaded only the first | Not diagnosed; the combined URL silently drops the second family | Two separate `<link>` tags in `index.html` |
| Landing page promised notes from past tenants and house rules | Those features did not exist yet | Built later (commits 2 and 4). Re-check any promise against reality before demos |
| Checkboxes and role buttons rendered at zero width in dark panels | A floated `<legend>` squeezed the button row | `.field .pills { clear: both }` |
| Save and Compare could miss fast clicks | State updates read stale values | Switched to functional `setState` |
| Hero layout: label row squeezed, headline broke badly, wordmark fell below the fold | Container widths and font size | Fixed in CSS |
| Tip said "2 more homes fit" but the list grew by 6 | The list also shows homes up to 25% over budget; the tip counts only homes within limits | Wording now says "within your limits" |
| My first tips test used a budget so low that no tip applied | Wrong test assumption, not a code bug | Test now builds its budget from the real data |
| No `ffmpeg` for reading a screen recording | Not installed | Pulled frames with macOS AVFoundation instead |
| **Docker image never built** | Docker is not installed on this Mac | **Still unverified.** The same single-server setup was tested without Docker |

## 6. Next step

**Immediate (do in this order):**

1. **Set your Git identity.** Commits use a placeholder, "AI HomeConnect team". Run `git config user.name "…"` and `git config user.email "…"`.
2. **Create a GitHub repository and push `main`.** CI has never run; it only starts after the first push.
3. **Deploy** on a host with a **persistent disk** (Railway or Fly.io) using the `Dockerfile`, with `COOKIE_SECURE=1` and `HC_DB` pointing at the disk. Render's free tier wipes files on restart and would lose all accounts. Build the Docker image on a machine that has Docker to confirm it works.

**Then:**

4. Run a **Lighthouse and accessibility audit** (target 90+) and fix what it finds. Add frontend tests.
5. **Self-host the fonts** so the site looks right offline (read Fontshare's licence first).
6. **Real data:** 15–20 real homes from your area and real locality ratings in place of the made-up ones.
7. **User study** with 10–15 people. Run `backend/evaluate.py` on their ratings for the results chapter. **Do not call anything a result until it comes from real participants.**
8. Write the report, 8–10 slides and the 3-minute demo video.

**Added since this note was written:** more workplaces and click-the-map office, rent price check, visit scheduler, rent checklist, forgot password by email, fonts (now Nunito Sans and Noto Sans Devanagari from npm `@fontsource`, open licence, bundled by Vite; the earlier Boska/Switzer download script is gone), CSV import of real figures, frontend tests.

**Not built, by choice:** messaging between matched flatmates (they email each other), learned ranking (needs real click data).

**Do not present as real:** the landing page's "past tenant" note is an example, sample homes are marked "sample", and the `eval/example_*` files only show a format.
