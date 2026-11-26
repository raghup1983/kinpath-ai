# Kinpath v1.4 — consolidated fictional simulation upgrade

## Install
Extract the ZIP contents into the existing repository root (the directory containing Dockerfile). Overwrite the four modified files. Leave render.yaml, the trained model, requirements, API key and hosting configuration unchanged.

```
git add cloud_app.py genai.py cloud_web/app.js cloud_web/index.html market_intelligence.py test_v14.py V14_DEPLOYMENT.md
git commit -m "Add interactive fictional assessments, guided conversation and career intelligence"
git push origin main
```

Render auto-deploys. After the new commit shows Live, refresh the hosted site with Ctrl+F5. Existing login is unchanged. No credentials are included in this update.

## Smoke test (one combined pass)
1. Load Baseline family and generate the report: 82.91%, 79.73%, 78.52%.
2. Ask the first guided question, then choose another question after the response. Confirm Turn 1 and Turn 2, live or cached AI mode and source links. The server passes prior preset questions and available server-cached answers, not free text. Four guided turns per UI conversation; start a new conversation to reset. The existing process-local request cap and provider fallback remain. Cached or fallback responses are labelled.
3. Return to Student, change preferred pathway to Chartered accountancy, generate again. Confirm the ranking changes; no manual model retraining.
4. Explore 30 career cards and market evidence; verify links and the distinction between 24 ranked and six unranked exploration cards.
5. Load Human review required. Verify that the report withholds recommendations and no AI panel is presented.
6. Reset; confirm fictional declaration and simulated consent are required to start. Choose one or two caregivers and enter fixed choices for an invented family only.

## Testing
Existing regression scripts test_api.py (25), test_dashboard.py (22), test_cloud.py (22 reported assertions), test_genai.py (17), and test_v14.py (29) were run successfully in the development environment. Node syntax check passed. New provider tests mock OpenAI; no paid call was made. Actual browser operation and hosted deployment of v1.4 are not yet verified.

## Limitations
Only static English questions are exposed. No adaptive question engine, unrestricted chat, database or individual accounts. Use fictional data only: the application cannot distinguish true personal responses from invented multiple-choice selections. Do not use it for real minors or personal data. Structured fields are strictly allowlisted; no free text, names or contact information are supported. Requests are processed without a persistent family database. The process-local GenAI cache retains aggregate responses; the request cap resets on process restart. Prior turns may be absent from cache after restart. API budget monitoring remains necessary. Shared demo authentication is not production access control.

The market library adds five dated public references and 30 exploration cards. Role-specific skill topics are suggestions, not verified occupational requirements. Role-specific Indian salaries, vacancy demand and AI-impact forecasts remain unverified. The six additional cards are not eligible for the frozen 24-pathway model ranking. Broad market evidence is supplied to the LLM only in the new simulation mediation path; factual claims must stay within supplied evidence. Source-ID validation is not proof that each generated claim is entailed. No real-time job market feed is used.
