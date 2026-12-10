# OneHop Backend (FastAPI + PostgreSQL)

`Next.js frontend → FastAPI → SQLAlchemy → your existing PostgreSQL 17 (onehop_db, 17 tables from onehop_schema.sql)` plus a WebSocket for live updates.
The backend never creates, drops or alters your tables. API reference: [`docs/API.md`](docs/API.md) (generated) and `/docs` when running.

## 1. Setup on Windows (PowerShell)
Needs Python 3.11+, Docker Desktop, Node 18+.
```powershell
cd C:\path\to\OneHop\database
docker compose up -d                          # starts onehop-postgres; data lives in the onehop_postgres_data volume

cd C:\path\to\OneHop\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1                  # if blocked:  Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env                                  # same POSTGRES_PASSWORD as database\.env; generate JWT_SECRET (command is in the file)
python -m scripts.verify_models               # compares models with your real tables. Expect: 17 tables compared, 0 problem(s)
python -m scripts.seed_destinations           # safe to repeat. Expect "Inserted 15 ..." the first time
uvicorn app.main:app --reload --port 8000
```
Check: http://localhost:8000/api/health → `{"status":"ok","database":"ok"}` · http://localhost:8000/docs

Frontend (second terminal): `cd ..\frontend; npm install; Copy-Item .env.example .env.local; npm run dev` → http://localhost:3000.
(`NEXT_PUBLIC_API_URL` is preferred; the old name `NEXT_PUBLIC_API_BASE_URL` still works.)

## 2. Tests (never touch your real database)
```powershell
.\scripts\create_test_db.ps1                  # creates onehop_test inside the same container and loads the schema
python -m pytest -q                           # 140 tests; refuses to run unless the database name ends in _test
```
Frontend UI workflow test (needs the backend running against the TEST database):
```powershell
# terminal 1 (backend/):  $env:POSTGRES_DB="onehop_test"; $env:RATE_LIMIT_ENABLED="false"; python -m scripts.seed_destinations; uvicorn app.main:app --port 8000
# terminal 2 (frontend/): npm run test:ui
```
It renders your real pages in **jsdom** (a simulated browser: no real layout and no Leaflet map) against the live API and PostgreSQL.

## 3. What was verified (this delivery)
| Check | Result |
|---|---|
| Models vs your SQL file, table by table (`verify_models`, `alembic check`) | 17/17 OK, 0 problems |
| Backend tests on your current schema | 140 collected: **138 passed, 2 skipped** (skips need optional migration 0002) |
| Backend tests on schema + migration 0002 | **140 passed**, 0 skipped |
| Frontend production build | OK, 22 routes; TypeScript clean |
| Service-layer journey, 2 users, real API + DB | 24/24 |
| UI workflow in jsdom, real API + WebSocket + DB | 13/13 |
| Real Google, real SMTP server, real Nominatim/OSRM, real browser | **not tested** (see section 9) |

Tested against PostgreSQL 16 here (no Docker in the build sandbox); the SQL used is not version-specific.

## 4. Architecture
```
app/main.py                      app, CORS, security headers, error handlers
app/core/                        config (env + safety checks), security (argon2, JWT), dependencies, exceptions, events (after-commit hooks)
app/database/                    connection, models.py (the 17 tables), compat.py (optional-column detection)
app/schemas/                     request/response validation (Pydantic)
app/api/endpoints/               thin HTTP layer: auth, oauth, users, destinations, trips, finance, maps, recommendations, notifications, ws
app/services/                    business rules: access.py (permissions), auth, trips, expenses, bookings, routes, maps, notifications, email, recommendation/
app/integrations/                email/ (templates + SMTP sender), oauth/google.py, bookings/ (provider adapters; internal only)
app/websockets/hub.py            live-update pub/sub
app/middleware/ratelimit.py      rate limits and login lockout
scripts/                         seed_destinations, verify_models, create_test_db.ps1, generate_api_docs
alembic/                         0001 baseline (no-op), 0002 optional destination metadata (NOT applied until you approve)
```
Why these choices: synchronous SQLAlchemy 2 + psycopg 3 (no sync/async mixing); services use the session directly (a repository layer would only add indirection at this size). **Side effects (WebSocket pushes, emails) run only after the transaction commits** (`core/events.py`), so nobody is told about something that was rolled back.

## 5. Security summary
- Passwords: Argon2. Access token: JWT, 15 min, held in browser **memory**. Refresh token: random, **HttpOnly SameSite=Lax cookie**, only its SHA-256 hash is stored; rotation on every refresh; replaying an old token revokes all sessions (theft detection). `POST /auth/logout-all` signs out every device.
- Sign-in abuse: 5 failed logins per email = 15 min lock; per-IP limits on signup, login, reset, Google, maps. (In memory: one process. Behind a proxy start uvicorn with `--proxy-headers --forwarded-allow-ips <proxy ip>`; with several workers use Redis.)
- Authorization: not a member = 404, wrong role = 403, on every trip-scoped route. Invitations give nothing until accepted. See the permissions table below.
- Startup refuses short `JWT_SECRET`; `ENVIRONMENT=production` refuses insecure cookies, non-https origin, console email.
- Logs never contain tokens, passwords, SMTP errors or full email addresses (`a***@example.com`). Dev emails go to files in `dev_outbox/` (git-ignored), not to the log.
- CORS: only `FRONTEND_ORIGIN`, with credentials. WebSocket checks `Origin`, authenticates by first message (token not in URL), authorises each trip subscription, drops removed members at once. Responses carry `nosniff`, `X-Frame-Options: DENY`; `/auth/*` is `no-store`.
- Booking and profile URLs must be http(s) (blocks `javascript:` links). Emails HTML-escape every value.

| Action | Viewer | Editor | Owner |
|---|---|---|---|
| Read trip, itinerary, expenses, bookings, routes | ✓ | ✓ | ✓ |
| Edit trip info, itinerary, bookings, routes, add expenses | | ✓ | ✓ |
| Edit/delete an expense | | only ones they created or paid | any |
| Mark a split settled | | only if they paid | ✓ |
| Invite, change roles, remove others, cancel/delete trip | | | ✓ |

## 6. Google sign-in (real OAuth flow; needs YOUR credentials)
1. Google Cloud Console → create a project → *APIs & Services → OAuth consent screen* (External, add your email as a test user).
2. *Credentials → Create credentials → OAuth client ID → Web application*. Authorised redirect URI: `http://localhost:8000/api/auth/google/callback`.
3. Put the client ID and secret in `backend/.env` (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`), restart the backend. The "Continue with Google" button becomes active.
How it works: state + nonce in a signed HttpOnly cookie; the server exchanges the code with the secret; the ID token's signature, issuer, audience, expiry, nonce and `email_verified` are checked; then the account is matched **by the verified email** (no database column stores Google's user id: see section 8). If a password account with that email was never verified, its password is replaced and sessions revoked (stops someone who pre-registered your email). No tokens appear in URLs.
**Status: implemented and unit-tested with a locally signed ID token and a fake provider; never run against real Google. Blocked until credentials are configured.**

## 7. Email (real SMTP; needs YOUR provider)
`EMAIL_MODE=smtp` plus `SMTP_HOST/PORT/USER/PASSWORD/EMAIL_FROM` (port 465 = SSL, otherwise STARTTLS). Examples: Gmail with an app password, Brevo, Mailgun, SES SMTP. Emails (HTML + plain text): verify, reset, invitation (also to people without an account), invitation response, trip cancelled/dates changed, booking status changed. Muted categories in the user's preferences are respected. Each email's status is recorded honestly: `accepted_by_smtp` (the server accepted it; it can still bounce), `failed`, or `written_to_dev_outbox`. A mail failure never fails the request. **Status: tested with a fake SMTP server; no real delivery tested.**

## 8. Database changes: needs your approval (nothing was applied to your database)
Migration `alembic/versions/0002_destination_metadata.py` is **additive and reversible**: four NULLABLE columns on `destinations` (`recommended_min_days`, `recommended_max_days`, `best_months`, `tags`) used for trip-duration, season and activity matching. The app works without it (those signals are skipped) and detects it automatically.
```powershell
docker exec onehop-postgres pg_dump -U onehop_user onehop_db > backup.sql     # 1. backup
alembic upgrade head                                                           # 2. adds the columns (touches no rows)
python -m scripts.seed_destinations                                            # 3. backfills editorial values for the 15 seed destinations
python -m scripts.verify_models                                                # 4. still 0 problems
alembic downgrade 0001_baseline                                                # undo: drops only those four columns
```
Other gaps (no change made): (a) Google user ids have no column (`oauth_accounts(user_id, provider, provider_user_id)` would be the fix); (b) trip-form fields *expected travellers / travel type / interests* have no columns (`trips.expected_travellers`, `travel_type`, `interests`); (c) no booking history table (history = created/updated times only); (d) `auth_tokens.token_type` only allows verification/reset, so invitations rely on login with the invited email instead of link tokens; (e) no admin flag (`ADMIN_EMAILS` is used); (f) trip `status` is derived from dates, only `cancelled` is stored.

## 9. Known limitations (honest list)
- Maps: calls to Nominatim and OSRM were **not made from the build sandbox** (network blocked); parsing, errors, timeouts, caching and throttling are tested with mocks. Public servers are for light use; `MAP_USER_AGENT` must identify you. The demo OSRM serves driving only, so walking/cycling are refused unless you set `OSRM_URL_WALKING/CYCLING`.
- Recommendations are rule-based (no machine learning). Ratings are empty in the seed data (not invented); budgets/popularity/months/tags are editorial estimates.
- Bookings are records typed by users, labelled `externally_verified: false`; no airline/hotel integration exists.
- Live updates are single-process (Redis pub/sub needed for several workers). Events are hints; the UI re-fetches.
- The UI test uses jsdom, not a real browser: layout, the Leaflet map and cookie-based refresh in a real browser were not exercised (the cookie logic is covered by backend tests).
- Profile picture upload is not built (URL only). Expense edit forms allow equal splits only (the API supports custom splits).
- Access tokens stay valid up to 15 minutes after logout.
