# SplitMate v3.0 — private group expense sharing
See RELEASE.md first for upgrade and Android build instructions; the original setup below remains applicable.


Full-stack deployment candidate. React/Vite PWA + FastAPI + PostgreSQL/Supabase Auth. Intended for a small trusted group, INR-only.
No service credentials or production records are included. The production frontend refuses to start without its three configuration variables. Dev mode without credentials uses demonstration data stored only on that device.

## Deploy (in this order)

### 1. Supabase (database and authentication)
1. Create a free project at https://supabase.com/dashboard.
2. Open SQL Editor, paste and run the full contents of `backend/schema.sql`.
3. In Authentication configuration disable new user signups. In Authentication > Users, create a user for each member with their actual email and a unique strong temporary password; mark email confirmed **only for addresses you have independently verified**, and deliver credentials privately. Each user should change their password from SplitMate Settings after signing in. Do not use a shared password. Account recovery is administrator-managed in this version.
4. Copy the project URL and publishable (or legacy anon) key from project settings. The public key is intended for the client. Never expose the database password or service-role key.
5. From Connect, copy the PostgreSQL connection string for the **transaction pooler** (IPv4 compatible) and replace the password placeholder with the real database password (URL encode special characters). Ensure SSL is required. Use the database role with access to the table created by schema.sql.

### 2. GitHub
Create a **private** repository, upload the contents of this folder, including the hidden .gitignore and .env.example files, or run:
```sh
git init
git add .
git commit -m "SplitMate v1.0"
git branch -M main
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```
Never commit populated .env files.

### 3. Render API
Create a new Web Service from your repo (or use the included render.yaml as a Blueprint).
- Root directory: backend
- Runtime: Python
- Build: pip install -r requirements.txt
- Start: uvicorn main:app --host 0.0.0.0 --port $PORT
- Free plan, health path /health
- Environment variables:
  DATABASE_URL = actual PostgreSQL pooler URL
  SUPABASE_URL = project HTTPS URL
  SUPABASE_ANON_KEY = publishable or anon key
  ALLOWED_EMAILS = comma-separated actual approved email addresses (including yourself)
  FRONTEND_ORIGINS = http://localhost:5173,https://YOUR-APP.vercel.app
Copy the assigned Render HTTPS URL. /health should respond with {"status":"ok"}.

### 4. Vercel frontend
Import the same GitHub repo. Root directory frontend; framework Vite; build npm run build; output dist.
Add build-time environment variables:
  VITE_SUPABASE_URL = same project URL
  VITE_SUPABASE_ANON_KEY = same public key
  VITE_API_URL = exact Render HTTPS origin, without /api
Deploy and copy your final Vercel HTTPS origin. Update FRONTEND_ORIGINS in Render to match exactly and redeploy Render. Keep CORS restricted to actual origins.

### 5. Verify using two actual accounts
- Open the Vercel link; account A signs in and creates a group with account B's approved email.
- Account B signs in in another browser/device and sees the same group.
- A adds a ₹100 expense paid by A split equally; B sees a ₹50 debt within 15 seconds or on refocus.
- B records the ₹50 external payment; both balances should become zero.
- Try editing and deleting an expense from its creator, and ensure another member cannot edit/delete it.
- Verify an unapproved user is denied; verify nonmembers cannot access another group.
- Test both themes and adding the app to the Android/iPhone home screen. Installation requires HTTPS, served by Vercel.
- Back up the database regularly. Free Render may sleep, and free Supabase may pause during inactivity. No offline writes or bank/payment processing are included.

## Development
```sh
cd frontend
npm ci
npm test
npm run dev
npm run build
```
To connect the local frontend, copy frontend/.env.example to frontend/.env.local and populate it; use Render URL or local API.
Backend:
```sh
cd backend
python -m venv .venv
# Activate the virtualenv for your OS
pip install -r requirements.txt
python -m unittest -v
uvicorn main:app --reload
```
Set backend env vars in your shell or IDE; .env.example is documentation, not auto-loaded.

## Scope and security
- Authenticated, allowlisted, email-confirmed users. Public signup disabled in Supabase.
- Group owner can add approved members. Existing membership scopes all requests. Expense creators alone can edit/delete their expenses; only payment participants record settlements.
- Integer paise amounts, equal or exact splits, deterministic debt suggestions. Settlement is a ledger entry, not a money transfer.
- PostgreSQL group document model for small groups; writes are protected by row locks, membership and amount validation on the server. RLS prevents direct access to ledger table via public client keys.
- Shared changes synchronize through periodic refresh (15 seconds) and window focus.
- PWA manifest and static-asset caching, responsive themes and animations, local export. Online access required for live data.
- Automated checks cover core arithmetic, access checks, invalid shares, and API health. Actual Supabase and multi-device end-to-end checks require service setup; do not consider this independently security audited.
