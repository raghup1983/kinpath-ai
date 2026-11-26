# Kinpath v1.3 — Live RAG and guided mediation Q&A

This update is a five-file overlay for the existing `Kinpath_Cloud_Demo` repository (plus this guide). It does not replace `render.yaml`, the trained model, Dockerfile, requirements, or existing inference APIs. Preserve the Free plan. No API key is included.

## Apply on Windows

Extract the overlay directly into the existing Git working directory (the directory containing `Dockerfile` and `render.yaml`). Accept replacement of `cloud_app.py`, `cloud_web/app.js`, and `cloud_web/index.html`. New files are `genai.py`, `test_genai.py` and this guide. In Command Prompt run each command separately:

```
git status
git add cloud_app.py cloud_web/app.js cloud_web/index.html genai.py test_genai.py GENAI_DEPLOYMENT.md
git commit -m "Add grounded Generative AI mediation demo"
git push origin main
```

Render should deploy the updated branch. If automatic deploy is disabled, use Manual Deploy > Deploy latest commit. Confirm the service is live. Without an API key, the new panel intentionally reports Retrieval-only fallback; the existing reports still work.

## Enable live AI

1. Create an API project and key at https://platform.openai.com/api-keys. Enable API billing separately if necessary. Restrict access and monitor usage. Project budget alerts are not a hard spending cap.
2. In Render > kinpath-capstone > Environment, add `OPENAI_API_KEY` as the secret key value and `OPENAI_MODEL` as `gpt-6.1-terra` (or another available Responses API model supporting structured output and low reasoning effort). Do not commit the API key or paste it into chat. The existing `DEMO_PASSWORD` is unchanged.
3. Save and redeploy. Load the Baseline family, generate its report and select a preset question under AI mediation. Click Ask AI counsellor. A genuine success displays Live Generative AI, the provider model, text, cited source references and limitations. A cache hit is marked Cached Generative AI response. Retrieval-only fallback is not live generation.
4. Test budget and evidence questions, verify cited source pages and confirm no claims about salary/demand absent evidence. Wellbeing scenario has no AI panel; the backend blocks AI calls on safety-gated reports. The baseline ranks remain unchanged (82.91%, 79.73%, 78.52%).

## Tests

From a Python environment with the existing pinned requirements installed, run `python test_api.py`, `python test_dashboard.py`, `python test_cloud.py`, `python test_genai.py`. Verified in the build environment: 25 original API checks, 22 dashboard checks, 22 reported hosted demo checks and 17 new offline RAG checks. JavaScript syntax check passed. New API test responses are mocked; no actual provider calls, live Render deployment, or browser interaction were tested here.

## Design and limitations

Only bundled scenario/question IDs are accepted. The server recomputes the report, retrieves official educational route evidence using the existing TF-IDF index, and sends a small aggregate context to the OpenAI Responses API. No raw assessment answers, arbitrary chat input or real personal data are accepted by this release. Structured output and source-ID validation restrict references, but do not prove every generated claim is accurate; human review remains necessary. The model cannot modify scores. The LLM is optional; the deterministic report stays available on failure. Calls are opt-in, limited to one concurrent request, 30 attempts per process lifetime, a short cooldown and 850 output tokens per request. Successful fixture/question answers are cached in memory; the cache and counter reset on process restart. These limits are not an account-wide billing cap. No actual personal intake, free-form multi-turn chat, updated salary/demand data, or production security is added here. API requests set store=false, which does not guarantee zero provider retention. Use only fictional data.
