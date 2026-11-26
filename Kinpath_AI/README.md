# Kinpath Common Ground Engine — technical handover

**Status:** offline academic proof of concept, counsellor-facing. Do not use for unsupervised decisions about minors or real-family deployment. No network calls, GPU or API key required for inference.

## Setup and run
Extract the ZIP. In its root, use a Python environment compatible with the recorded dependencies (see `environment.json`).

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python test_inference.py
python inference.py --input samples/stage4_family_input.json --output demo_report.json
```

The sample is fictional. No family data is stored by the inference module itself. The optional output file persists the report; protect it if using anything other than test data. Never load untrusted joblib artifacts (pickle-based). Use only the trusted bundle produced by the notebook. Do not expose this script directly to the internet; it is not a secure service.

## Python integration

```python
from inference import KinpathInference
engine = KinpathInference('.')
report = engine.predict(session_json_dict)
```

Input follows the Family Intake counsellor JSON export: `counselee.consent` must be boolean `true`; `teen`, `mother`, `father` each use `answers` arrays with `id` and integer `option_index` (0–3). One participating parent is supported. Optional `preferred_pathways` uses exact names from `data/extracted/career_pathways.json`; optional `family_field` is a prototype category. The wrapper ignores other metadata, including names, gender, transcripts, scores calculated by the UI and answer text. It recomputes scores. No actual consent verification, authentication, access control or retention service is implemented. A true consent flag is only a software gate. The original UI export may not populate optional career preferences; mapping them to exact names is a frontend integration task.

Output contains `status`, `audience`, `prototype_only`, `candidates`, `gap_actions`, `opening`, `limitations`, and (for recommendation/exploration status) `model_diagnostics`. Statuses: `consent_required`, `insufficient_answers`, `human_review_required`, `no_feasible_candidate`, `exploration_only`, `provisional_shortlist`. Do not treat exploration as a stream verdict. Never display the counsellor report directly to the family. No raw item-level answers are returned. Invalid input raises an exception in Python or exits with status 1 in CLI.

## Retraining

```bash
python train_model.py --project-dir .
python test_inference.py
```

Training reads the frozen Stage 2 benchmark: 208 exhaustive rule-labelled answer pairs; 166 train and 42 test. It compares Logistic Regression, Decision Tree and Random Forest, selecting by training-only five-fold stratified CV macro F1. GroupKFold tests unseen question types. Saved model is fitted on the training partition. Reference rules are authoritative in inference. The trained classifier is an experimental rule-distillation model; it has not learned from real-family outcomes. Retraining must use matching source and features. To rebuild the TF-IDF index from public evidence, rerun the full Colab notebook. The notebook exports a version-matched package.

## Evidence and limitations

24 prototype role cards (11 with partial official route coverage), 11 curated documents, TF-IDF lexical retrieval and deterministic templates. Not a live LLM/RAG generation service. The charter target is 30 role cards; salary, costs, role-specific AI impact, demand and eligibility remain incomplete or unverified. No video transcription, real-family validation, psychometric validation, production security or legal compliance certification. Fit scores are heuristic indices, not probabilities. No real-life career decisions should be made from this proof of concept alone. Human review required. Budget checks depend on prototype costs and timeline assumptions. Ten curated retrieval queries are a functional benchmark, not generalisation evidence.

## Package contents
`train_model.py`, `inference.py`, `test_inference.py`, `engine/`, `models/`, `knowledge_base/`, `data/extracted/`, `data/training/`, `samples/`, `evaluation/`, `requirements.txt`, `environment.json`. Model metadata and evaluation tables describe the exact packaged training run. See `evaluation/stage6_checks.json` for integration checks.
