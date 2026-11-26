# Kinpath hosted capstone demo (v1.2-demo)

Use `cloud_app:app` for hosting; `app:app` and `run.py` are the original **local-only** editable assessment demo. The Dockerfile starts the cloud app automatically. This hosted version accepts only bundled fictional scenario IDs and does not accept personal assessment submissions. It uses a shared HTTP Basic demo password over HTTPS, not individual accounts. No live LLM is implemented.

## Render deployment
1. Create a private GitHub repository. Push the contents of this folder (Dockerfile and render.yaml at repository root). Never commit secrets or real family data.
2. Sign in at https://dashboard.render.com/ and connect GitHub. New > Blueprint, select the repository and main branch; use the existing render.yaml. Review the plan and charges before deploying. The configured plan is Starter; change to `free` in render.yaml before pushing if you prefer a free trial and accept cold starts and resource limits.
3. Set DEMO_PASSWORD to a unique random password with at least 16 characters when prompted. DEMO_USER is reviewer. Keep the password outside Git and share separately with authorized reviewers. Render supplies PORT and RENDER_EXTERNAL_HOSTNAME; do not override them. The Dockerfile uses the assigned port; health check is /healthz.
4. After a successful deploy, open the assigned HTTPS URL. Enter the demo credentials. Load the baseline fictional family, then Generate counsellor report. Check all five scenarios, charts and print preview. The unauthenticated /healthz should return {"status":"ready"}; other pages and API routes require authentication. Do not enable the local editable endpoints on the hosted service.
5. Delete or suspend the service when the capstone is complete if no longer required. Rotate the password if it is disclosed.

## Local verification (optional)
Install requirements in a Python 3.13 virtual environment and run `python test_cloud.py`. This test sets test-only credentials inside its own process. For a manual local hosted-mode test, set DEMO_USER and DEMO_PASSWORD in your terminal and run `python -m uvicorn cloud_app:app --host 127.0.0.1 --port 8000 --no-access-log`. Use a temporary local test password, not a production secret. The HTTP test suite and JS syntax check passed locally; Docker build and actual Render/browser deployment have not been executed. The bundled model and dependency versions are unchanged from the v1.1 authoring package.

This is a fictional-data, password-protected technical demonstration, not a production family counselling service. Model accuracy measures rule-label agreement, and career estimates are not validated. Production use requires separate security, privacy, consent, access controls and independent validation.
