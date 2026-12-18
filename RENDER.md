# Render free-tier demo

[Deploy the demo on Render](https://render.com/deploy?repo=https://github.com/Raunak827/plagiarism-detector/tree/codex/render-free)

This branch runs the React app and FastAPI in one Docker web service on the Free plan. No database or persistent disk is provisioned. It uses quantized MiniLM with ONNX Runtime and compares PDFs against the bundled sample paper in memory. It does not access your local PostgreSQL collection. Similarity does not establish plagiarism.

1. Open the deployment link and check that the web service is on **Free**.
2. Render generates `REVIEW_PASSWORD` in the service’s Environment tab. Save it in your password manager.
3. Deploy, then open the HTTPS URL and sign in as `review` with that password. Upload [the bundled sample](backend/sample_paper.pdf) to check for a direct match.
4. For optional Gemini review, add `GEMINI_API_KEY` in the service's Environment settings and redeploy. This sends borderline text and its closest reference passage to Google. Use only documents you may share. Without a key these passages are marked unverified. Never put secrets in the repository.

The upload limit is 5 MiB. The service processes one PDF at a time. The public readiness endpoint is `/healthz`. The user interface and API require authentication. Automatic deployment is disabled so updates require a manual deploy.

Render [free services](https://render.com/docs/free) sleep after 15 minutes of inactivity and share a monthly allowance across the workspace. A cold start can delay the first visit. This configuration is intended for a small personal demo.
