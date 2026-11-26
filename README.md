# Kinpath Web v1.1 | Enhanced counsellor dashboard

Stages 7–9: FastAPI backend, responsive HTML/CSS/JavaScript frontend, and integration with the Stage 6 trained model. Stage 10: local API verification and browser test script. **Fictional inputs only.** This is a local demonstration, not an authenticated or privacy-secure family service. It has no database, no private user sessions, no live LLM or video processing, no adaptive probes, and no production deployment.

## Quick start (Windows)

1. Extract `Kinpath_Web_v1_1.zip` and open a terminal in the `Kinpath_Web_v1_1` directory (the folder containing `run.py`). Install Python 3.13 (64-bit) if necessary. The supplied model was built with Python 3.13.5 and scikit-learn 1.8.0.
2. Create the virtual environment and install the exact dependency versions:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

3. Open http://127.0.0.1:8000/ in your browser. Click **Load fictional family**, then **Generate counsellor report**. Expect 26 pair comparisons, zero rule–ML disagreements and three provisional recommendations (82.91%, 79.73%, 78.52%). Stop the server with Ctrl+C.

## macOS / Linux

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

The server binds only to loopback. Do not use a public tunnel, deploy publicly, or change the host binding for real data. Do not open `web/index.html` directly; it uses same-origin API calls from the running server.

If port 8000 is busy, stop the other service or run `python -m uvicorn app:app --host 127.0.0.1 --port 8001 --no-access-log` and open the corresponding localhost URL. First dependency installation requires internet; runtime inference does not. Educational source links require internet when opened.

## API contract

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Web application |
| GET | `/api/v1/health` | Model readiness, counts and version |
| GET | `/api/v1/assessment` | Static English question bank and 24 pathway labels |
| GET | `/api/v1/demo` | Bundled fictional family input |
| POST | `/api/v1/recommend` | Original unchanged report contract |
| POST | `/api/v1/counsellor-report` | Enhanced report with aggregate per-caregiver gaps and fit scores |
| GET | `/api/v1/scenarios` | List five fictional demo scenarios |
| GET | `/api/v1/scenarios/{scenario_id}` | Load a specific fictional scenario |
| GET | `/openapi.json` | OpenAPI contract |
| GET | `/docs` | Interactive Swagger UI (may require internet for CDN assets) |

Example JSON (illustrates the schema; this short example intentionally produces `insufficient_answers`):

```json
{"counselee":{"consent":true},"teen":{"answers":[{"id":"t_weather","option_index":0}],"preferred_pathways":[]},"mother":{"answers":[{"id":"p_weather","option_index":0}],"preferred_pathways":[]}}
```

For a full input, use `Kinpath_AI/samples/stage4_family_input.json`. Optional caregiver objects may be omitted. The API accepts only static question IDs for their track, strict integer answer indices, and up to three valid distinct pathway names. It rejects unexpected fields when consent is true. `counselee.consent` is a simulated flag for fictional data, not a real consent process. The original HTML export requires an adapter: send only IDs/option indices and exact pathway labels, not raw answer text, profiles, adaptive question IDs, transcripts or other fields. The engine's source scoring assumptions remain unchanged.

Response fields include `status`, `candidates`, `gap_actions`, `opening`, `limitations` and, for eligible report states, `model_diagnostics`. A successful HTTP status does not imply the family is eligible for a recommendation; check the business status. Input errors use 422, unsupported content type 415, cross-origin submissions 403, oversized body 413. No family submissions are persisted by this app. Answers remain in browser memory until reset/reload. Separate screens do not constitute private accounts or access controls.

## Test and verify

```bash
python test_api.py
python test_dashboard.py
node --check web/app.js  # optional, if Node is installed
```

25 original HTTP integration assertions and 22 new dashboard assertions passed in the authoring environment against the actual Stage 6 model. JavaScript syntax validation passed. The browser automation test is supplied but direct browser navigation to localhost was blocked by the authoring environment's browser policy. Run it on your machine to confirm browser interaction:

```bash
python -m pip install playwright
python -m playwright install chromium
python test_browser.py
```

The test launches a temporary loopback server on port 8765, loads the demo, checks the scores/citation links, edits and clears an answer, resets and checks mobile width. You can also execute manually using the quick start. `CHROMIUM_PATH` optionally points to a locally installed Chromium executable.

## Model packaging and reproducibility

The enclosed `Kinpath_AI` directory is the previously generated local Stage 6 handover package, using scikit-learn 1.8.0. It has not been retrained for this application. Its existing inference module checks the exact scikit-learn version, source/schema consistency and classifier hash. Use only trusted package files: Joblib deserialization is pickle-based. Your Colab-generated package may use a different scikit-learn version; do not mix individual model/index files across versions. If replacing it, replace the entire `Kinpath_AI` directory and recreate the environment using its exact requirements. Retest both the original inference and the HTTP interface.

## Implementation scope and future work

- Frontend: 20 static student prompts with both caregivers (19 for one), 19 static prompts for each participating caregiver, optional career preferences, review counts, sample data and counsellor report. Adaptive probes and translation are not implemented in this new UI.
- Backend: stateless JSON API, one model load at startup, local request validation, consent and wellbeing escalation, existing career ranking and evidence retrieval. Rule labels remain authoritative and the ML comparison is experimental.
- Real deployment requires authenticated role-specific sessions, consent/assent records, access control, encrypted storage and transport, retention/deletion policies, audit, privacy and security review, expert validation, and independent family testing. Current recommendations are heuristic, costs and durations are prototype estimates, and cited educational route coverage is partial. Live LLM, salary/demand validation and video processing remain out of scope.

## v1.1 dashboard release

This is a separate full package; preserve your original v1.0 folder. The model/index and inference engine are byte-for-byte unchanged. The Windows UTF-8 regression-test fix is included. No new runtime dependencies.

Select a demo scenario in the left rail and click **Load fictional family**, then **Generate counsellor report**. The default remains the baseline family.

| Scenario | Expected result |
|---|---|
| Baseline family | Software engineering 82.91%, data science 79.73%, core engineering 78.52%; 26 comparisons |
| Career preference shift | Chartered accountancy 81.36%; student preference only |
| One caregiver | Software engineering 88.67%; 13 comparisons |
| Limited budget | Chartered accountancy 77.41%; all shortlisted prototype costs at most ₹5 lakh |
| Human review required | No career candidates or individual fit scores; wellbeing escalation message |

The new comparison panel displays the engine's existing individual and combined heuristic scores. The family gap map exposes only aggregated categories, never question-level answer pairs; its caregiver filter changes the count chart. The report includes the number of screened/blocked pathways and count of caregiver differences (when two caregivers participate). The **Print / Save as PDF** button invokes the browser print dialog; choose Save as PDF and check the preview. It is not a server-side PDF generator. Keep the printed report private; use fictional data only.

### v1.1 verification

25 original regression checks, 22 new dashboard checks and JavaScript syntax check passed locally. Full browser execution was blocked by the authoring browser's localhost policy. On Windows, run the two test scripts using the virtual environment, and manually verify all five scenarios, the chart filter, print preview, reset and Swagger endpoints. Browser automation script is optional and requires Playwright. The prior v1.0 TC08 and TC09 manual checks were not confirmed. TC02 functional ranking passed, but exact manual input was not confirmed.

The enhanced endpoint returns only counsellor-oriented aggregates, not private answers. There is still no authentication, no session database, no live LLM and no secure real-family intake. Do not expose beyond localhost.
