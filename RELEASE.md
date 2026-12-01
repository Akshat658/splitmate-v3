# SplitMate v3.0 — release candidate
This source bundle includes the web frontend, API, Android wrapper, automated APK build and testing workflows. No production data or credentials are included.

## Upgrade safely (existing project)
The existing JSONB table and authentication users remain compatible. No SQL migration is required. Back up the database before deployment. Old frontend/backend versions do NOT correctly interpret multi-payer transactions. Deploy the new backend and frontend together before recording any multiple-payer expense; don't run old and new clients against the same writable database. Refresh installed PWAs after deployment.

Recommended private test: create a new Git branch, isolated Supabase project (schema.sql, approved test accounts), and separate Render service. Use a Vercel preview deployment with the three VITE variables pointing to the test backend and test Supabase. Set Render FRONTEND_ORIGINS to the exact preview URL. Test using two accounts; do not use the live friends' data. Existing setup instructions in README still apply.

## Android
The APK is a native Android WebView shell for the same HTTPS production or test Vercel site, not a separate ledger. No Android SDK or Gradle installed in the development environment; the APK binary is not supplied and build/device behavior is not verified.
1. Push the source to your private repository, including .github/workflows/android.yml.
2. Open Actions > Private Android APK > Run workflow, select your branch, supply the exact HTTPS Vercel origin (no slash).
3. Once the workflow completes, download SplitMate-private-APK from Artifacts, unzip and install app-debug.apk on your own Android device. This is a debug-signed private testing APK; do not distribute publicly. Debug signing keys may differ between workflow runs; uninstall/reinstall may be necessary (server records remain).
4. For a stable signed release, configure a private signing key in your own CI secret store or Android Studio. Never commit it.
The iPhone remains a Safari-installed PWA (Share > Add to Home Screen).

## Included
- Original forest/lime UI, light/dark mode, five mobile tabs, expanding expense animation, accessible reduced motion.
- Groups, group types, approved member addition, link for existing members, settings, shared notes, leave/delete safeguards, simplified/direct debt modes.
- One-to-one circles; friend balances by group, search/filter, dated expense and settlement timeline.
- Single/multiple payers; equal, exact, percent, weighted, adjustment split; separate paid and owed values; exact paise rounding.
- Expense notes, image receipt attachment (650 KB limit), comments, editing/deletion by creator.
- Full/partial settlements, totals by person/category, CSV and JSON export, profile name/password, PWA.
- INR only. No real money movement, paid subscription, currency exchange, bank integration, premium receipt OCR, push/email notification service, public invitation or QR scanning. Existing approved member links do not auto-enroll anyone. Creator cannot leave without deleting a settled group. Debt mode is locked after settlements to avoid changing counterparties.

## Verification
8 JS tests pass. Frontend Vite production build succeeds. 9 Python pure/model/auth/health tests passed with a deliberately unavailable DB-driver stub; psycopg cannot be installed in this environment, so no PostgreSQL integration testing. Python syntax compiles. GitHub Actions will run real dependency-backed tests. Browser runtime and Android SDK were unavailable; no visual/device or live end-to-end validation. Release candidate, not certified production-ready.
