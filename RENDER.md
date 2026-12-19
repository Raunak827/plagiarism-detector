# Render free-tier demo

[Deploy the demo on Render](https://render.com/deploy?repo=https://github.com/Raunak827/plagiarism-detector/tree/codex/render-free)

This branch runs the React app and FastAPI in one Docker web service on the Free plan. No database or persistent disk is provisioned. It uses quantized MiniLM with ONNX Runtime and compares PDFs against the bundled sample paper in memory. It does not access your local PostgreSQL collection. Similarity does not establish plagiarism.

1. Open the deployment link and check that the web service is on **Free**.
2. Render generates `REVIEW_PASSWORD` in the service’s Environment tab. Save it in your password manager.
3. Deploy, then open the HTTPS URL and sign in as `review` with that password. Upload [the bundled sample](backend/sample_paper.pdf) to check for a direct match.
4. For optional Gemini review, add `GEMINI_API_KEY` in the service's Environment settings and redeploy. This sends borderline text and its closest reference passage to Google. Use only documents you may share. Without a key these passages are marked unverified. Never put secrets in the repository.

The upload limit is 5 MiB. The service processes one PDF at a time. The public readiness endpoint is `/healthz`. The user interface and API require authentication. Automatic deployment is disabled so updates require a manual deploy.

Render [free services](https://render.com/docs/free) sleep after 15 minutes of inactivity and share a monthly allowance across the workspace. A cold start can delay the first visit. This configuration is intended for a small personal demo.

## Google sign-in and daily limits

The hosted app switches from the shared login to Google when **both** settings below are present. There is no password bypass in Google mode. Local development and the PostgreSQL Compose app are unchanged.

1. In [Google Auth Platform](https://console.cloud.google.com/auth/overview), configure Branding and Audience. Choose External for visitors outside your organization. Add test users while testing. To allow other Google users, publish the app under Audience after testing. Create a **Web application** client under [Clients](https://console.cloud.google.com/auth/clients). For the current deployment, set **Authorized JavaScript origins** to `https://raunak-plagiarism-detector-8ajk.onrender.com`. For a fork, use its own HTTPS origin, without a path. This popup flow uses a client ID only. No redirect URI or client secret is needed.
2. Create a [Neon Free](https://neon.com/pricing) PostgreSQL project. Use Connect to copy its pooled connection string with SSL enabled. Use a dedicated database with permission to create the counter table.
3. In Render, open the existing service's Environment page. Set `GOOGLE_CLIENT_ID` to the web client ID and `QUOTA_DATABASE_URL` to the private connection string. Optionally set `DAILY_UPLOAD_LIMIT` to a positive integer (default 5). Keep the other variables. Save and deploy. Never commit the connection string or share it in chat.
4. Open the HTTPS site in a private window. Sign in, upload a sample and confirm the displayed count decreases. Sign out and back in to verify persistence. A test account with a limit of one can be used to check HTTP 429. Restore the intended limit afterwards.

The server verifies the Google ID token, audience and login nonce. A signed, secure HttpOnly cookie lasts up to 24 hours or until the service restarts. Users may need to sign in again after a free-tier cold start. Counters survive restarts. PostgreSQL stores one row per account in `review_usage` with a hashed Google subject identifier, UTC date and count. Names, email addresses and PDFs are not stored in this table.

The allowance resets at midnight UTC. A valid PDF counts once when admitted for analysis, including partial results and downstream failures. Malformed, oversized or busy requests do not count. The service refuses new analyses if the database is unavailable. A per-account limit does not guarantee a global Gemini or hosting budget. Use free plans and monitor usage before opening access broadly.

For isolated authentication tests install `pytest fastapi httpx2 psycopg2-binary itsdangerous "google-auth[requests]"` in a Python 3.12 environment and run `python -m pytest backend/tests_render`. Set `TEST_DATABASE_URL` to a disposable PostgreSQL database to include the concurrent counter test.
